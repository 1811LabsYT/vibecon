import json
import asyncio
import pathlib

import anthropic
from anthropic import AsyncAnthropic
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings
from db import get_supabase_client
import context_assembler
import tools  # noqa: F401 — ensures all @register decorators fire
from tools.registry import dispatch as tool_dispatch
from logger import get_logger

logger = get_logger("orchestrator")

_PROMPTS_DIR = pathlib.Path(__file__).parent / "prompts"
PROMPT_TEMPLATE = (_PROMPTS_DIR / "orchestrator_prompt.md").read_text()
TOOLS = json.loads((_PROMPTS_DIR / "tool_schemas.json").read_text())

client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY or "placeholder-key")


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception_type((
        anthropic.APIError,
        anthropic.RateLimitError,
        anthropic.APIConnectionError,
    )),
    reraise=True,
)
async def _call_claude(system_prompt: str, messages: list) -> anthropic.types.Message:
    return await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        system=system_prompt,
        tools=TOOLS,
        messages=messages,
    )


async def run(business_id: str, session_id: str, user_message_text: str,
              source_message_id: str) -> dict:
    """Run the orchestrator with conversation history and multi-turn tool execution."""
    supabase = get_supabase_client()
    ctx = await context_assembler.assemble(business_id, session_id)

    # Replace {{placeholders}} — NOT .format() due to JSON curly braces in prompt
    system_prompt = PROMPT_TEMPLATE
    for key, value in ctx.items():
        system_prompt = system_prompt.replace("{{" + key + "}}", str(value))

    # Fetch recent conversation history (last 20 messages)
    try:
        history = (
            supabase.table("messages")
            .select("direction, raw_text, modality, received_at")
            .eq("business_id", str(business_id))
            .order("received_at", desc=True)
            .limit(20)
            .execute()
        )
        turns = list(reversed(history.data))  # Chronological order
    except Exception as e:
        logger.warning("history_fetch_failed", error=str(e))
        turns = []

    # Build Claude messages array from history
    claude_messages = []
    for msg in turns:
        raw = msg.get("raw_text") or ""
        if not raw.strip():
            continue
        if msg["direction"] == "inbound":
            claude_messages.append({"role": "user", "content": raw})
        elif msg["direction"] == "outbound":
            claude_messages.append({"role": "assistant", "content": raw})

    # Ensure the current message is the last user turn
    if not claude_messages or claude_messages[-1].get("content") != user_message_text:
        claude_messages.append({"role": "user", "content": user_message_text})

    # CRITICAL: Claude requires alternating user/assistant turns
    cleaned = []
    for msg in claude_messages:
        if cleaned and cleaned[-1]["role"] == msg["role"]:
            cleaned[-1]["content"] += "\n" + msg["content"]
        else:
            cleaned.append(msg)
    claude_messages = cleaned

    # Ensure first message is "user" role (Claude requirement)
    if claude_messages and claude_messages[0]["role"] == "assistant":
        claude_messages = claude_messages[1:]

    # Ensure last message is "user" role
    if claude_messages and claude_messages[-1]["role"] != "user":
        claude_messages.append({"role": "user", "content": user_message_text})

    # Fallback: if no messages at all
    if not claude_messages:
        claude_messages = [{"role": "user", "content": user_message_text}]

    logger.info("orchestrator_history",
                business_id=business_id,
                history_turns=len(claude_messages),
                trace_id=str(source_message_id))

    all_tool_results = []
    messages = claude_messages

    for turn in range(8):  # Hard cap
        logger.info("orchestrator_turn", turn=turn, trace_id=str(source_message_id))

        response = await _call_claude(system_prompt, messages)

        tool_uses = [b for b in response.content if b.type == "tool_use"]
        text_blocks = [b.text for b in response.content if b.type == "text"]

        logger.info(
            "claude_response",
            turn=turn,
            tool_calls=[t.name for t in tool_uses],
            text_preview=" ".join(text_blocks)[:200],
            stop_reason=response.stop_reason,
            usage={"input": response.usage.input_tokens, "output": response.usage.output_tokens},
            trace_id=str(source_message_id),
        )

        # If no tool calls, this is the final answer
        if not tool_uses:
            reply_text = " ".join(text_blocks).strip()
            return {
                "reply_text": reply_text,
                "tool_results": all_tool_results,
                "stop_reason": response.stop_reason,
                "turns": turn + 1,
            }

        # Dispatch all tool calls in parallel
        results = await asyncio.gather(*[
            tool_dispatch(
                name=tc.name,
                business_id=business_id,
                session_id=session_id,
                source_message_id=source_message_id,
                tool_input=tc.input,
            )
            for tc in tool_uses
        ])

        for tc, result in zip(tool_uses, results):
            logger.info("tool_result", tool=tc.name,
                        result_preview=str(result)[:300],
                        trace_id=str(source_message_id))
            all_tool_results.append({
                "tool": tc.name,
                "input": tc.input,
                "result": result,
            })

        # Append assistant turn + tool results to messages
        messages.append({"role": "assistant", "content": response.content})
        messages.append({
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": json.dumps(result, default=str),
                }
                for tc, result in zip(tool_uses, results)
            ],
        })

    logger.warning("orchestrator_loop_limit", business_id=business_id,
                    trace_id=str(source_message_id))
    return {
        "reply_text": "(loop limit reached)",
        "tool_results": all_tool_results,
        "stop_reason": "max_turns",
        "turns": 8,
    }
