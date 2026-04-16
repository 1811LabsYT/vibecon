from logger import get_logger

logger = get_logger("tools.registry")

TOOL_REGISTRY: dict[str, object] = {}


def register(name: str):
    """Decorator to register a tool function."""
    def decorator(fn):
        TOOL_REGISTRY[name] = fn
        return fn
    return decorator


async def dispatch(name: str, business_id: str, session_id: str,
                   source_message_id: str, tool_input: dict) -> dict:
    """Dispatch a tool call by name."""
    fn = TOOL_REGISTRY.get(name)
    if not fn:
        return {"error": f"unknown tool: {name}"}
    try:
        return await fn(
            business_id=business_id,
            session_id=session_id,
            source_message_id=source_message_id,
            **tool_input,
        )
    except Exception as e:
        logger.exception("tool_failed", tool=name, error=str(e))
        return {"error": str(e)}
