from tools.registry import register
from db import get_supabase_client
from logger import get_logger

logger = get_logger("tools.merge_entities")


@register("merge_entities")
async def merge_entities(
    business_id: str,
    source_message_id: str,
    loser_id: str,
    winner_id: str,
    **_,
) -> dict:
    """Consolidate two entities that are the same person."""
    supabase = get_supabase_client()

    # Delete duplicate tags that would violate unique constraint
    try:
        supabase.rpc("execute_raw_sql", {
            "query": f"""
            DELETE FROM tags
            WHERE target_table = 'entities'
              AND target_id = '{loser_id}'
              AND tag IN (
                  SELECT tag FROM tags
                  WHERE target_table = 'entities'
                    AND target_id = '{winner_id}'
              )
            """
        }).execute()
    except Exception as e:
        logger.warning("tag_dedup_before_merge_failed", error=str(e))

    try:
        supabase.rpc("merge_entities", {
            "p_loser_id": loser_id,
            "p_winner_id": winner_id,
            "p_source_message": str(source_message_id),
        }).execute()

        logger.info("merge_entities", winner_id=winner_id, loser_id=loser_id)
        return {"status": "merged", "winner_id": winner_id, "loser_id": loser_id}
    except Exception as e:
        logger.warning("merge_entities_failed", error=str(e))
        return {"error": f"Merge failed: {str(e)}. RPC may not exist yet."}
