from tools.registry import register

STUB_TOOLS = [
    "get_customer_card",
    "query_data",
    "update_entry",
    "enrich_recent_entry",
    "draft_message",
    "merge_entities",
    "generate_image",
]

for _tool_name in STUB_TOOLS:
    def _make_stub(name=_tool_name):
        async def stub_fn(**kwargs):
            return {
                "status": "not_implemented_yet",
                "message": f"{name} will be available soon. Proceed without it for now.",
            }
        register(name)(stub_fn)
    _make_stub()
