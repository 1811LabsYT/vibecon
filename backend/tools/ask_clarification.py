from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.ask_clarification")


@register("ask_clarification")
async def ask_clarification(
    business_id: str,
    session_id: str,
    source_message_id: str,
    question: str,
    quick_options: list = None,
    pending_context: dict = None,
    **_,
) -> dict:
    """Ask the owner for clarification, stashing context for resumption."""
    supabase = get_supabase_client()

    logger.info("ask_clarification", question=question, session_id=session_id)

    # Stash pending context in session_state (table may not exist)
    if pending_context and supabase:
        try:
            supabase.table("session_state").upsert({
                "session_id": session_id,
                "business_id": str(business_id),
                "pending_context": pending_context,
            }).execute()
        except Exception as e:
            logger.warning("session_state_upsert_failed", error=str(e))

    return {
        "question": question,
        "quick_options": quick_options or [],
        "status": "awaiting_answer",
    }
