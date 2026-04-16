import json
import pathlib

import anthropic
from anthropic import AsyncAnthropic
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import settings
import context_assembler
from logger import get_logger

logger = get_logger("orchestrator")

# Load prompt and tools at import time
_PROMPTS_DIR = pathlib.Path(__file__).parent / "prompts"
PROMPT_TEMPLATE = (_PROMPTS_DIR / "orchestrator_prompt.md").read_text()
TOOLS = json.loads((_PROMPTS_DIR / "tool_schemas.json").read_text())

# Client initialized once; only fails when actually called if key is empty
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
async def _call_claude(system_prompt: str, user_message: str) -> anthropic.types.Message:
    return await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        system=system_prompt,
        tools=TOOLS,
        messages=[{"role": "user", "content": user_message}],
    )


async def run(business_id: str, session_id: str, user_message_text: str) -> dict:
    """Run the orchestrator: assemble context, call Claude, return planned actions."""
    ctx = await context_assembler.assemble(business_id, session_id)

    # Replace {{placeholders}} in prompt template — NOT .format() due to JSON curly braces
    system_prompt = PROMPT_TEMPLATE
    for key, value in ctx.items():
        system_prompt = system_prompt.replace("{{" + key + "}}", str(value))

    logger.info(
        "calling_claude",
        business_id=business_id,
        session_id=session_id,
        message_preview=user_message_text[:100],
    )

    response = await _call_claude(system_prompt, user_message_text)

    tool_uses = [b for b in response.content if b.type == "tool_use"]
    text_blocks = [b.text for b in response.content if b.type == "text"]

    result = {
        "tool_calls": [
            {"id": t.id, "name": t.name, "input": t.input}
            for t in tool_uses
        ],
        "reply_text": " ".join(text_blocks).strip(),
        "stop_reason": response.stop_reason,
        "usage": {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    }

    logger.info(
        "claude_response",
        business_id=business_id,
        tool_calls=[tc["name"] for tc in result["tool_calls"]],
        reply_text_preview=result["reply_text"][:200],
        stop_reason=result["stop_reason"],
        usage=result["usage"],
    )

    return result
