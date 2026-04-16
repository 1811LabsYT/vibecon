# Import tool modules so @register decorators fire
from tools import resolve_entity
from tools import log_commitment
from tools import log_transaction
from tools import ask_clarification
from tools import get_customer_card
from tools import query_data
from tools import update_entry
from tools import enrich_recent_entry
from tools import merge_entities
from tools import draft_message
from tools import generate_image

from tools.registry import TOOL_REGISTRY
from logger import get_logger

logger = get_logger("tools")
logger.info("tools_registered", tools=list(TOOL_REGISTRY.keys()), count=len(TOOL_REGISTRY))
