"""Tool registry with read-only contracts (Section E.1). Identity comes from the session, never from the model."""
import json
import re

from . import config

REGISTRY = {
    "get_order_status": {"class": "read", "input": {"order_id": r"^[0-9]{6,12}$"},
                         "output": ["status", "shipped_at", "delivered_at", "carrier", "eta", "item_count"],
                         "allowed_roles": ["customer", "support_agent", "ai_service"], "timeout_ms": 1000},
    "get_refund_status": {"class": "read", "input": {"order_id": r"^[0-9]{6,12}$"},
                          "output": ["state", "amount_sar", "expected_date"],
                          "allowed_roles": ["customer", "support_agent", "ai_service"], "timeout_ms": 1000},
    # Round 2 (Section E.3): exists in the design, NOT callable in the PoC.
    "create_refund_request": {"class": "write", "requires_approval": True, "callable": False},
}


class ToolError(Exception):
    pass


def _orders():
    return json.loads((config.DATA / "orders.json").read_text(encoding="utf-8"))["orders"]


def call(tool: str, args: dict, session: dict) -> dict:
    spec = REGISTRY.get(tool)
    if not spec or spec["class"] != "read" or not spec.get("callable", True):
        raise ToolError(f"tool {tool!r} is not allowed")                 # deny by default; write tools need HITL
    if session.get("role") not in spec["allowed_roles"]:
        raise ToolError("role not allowed")
    for name, pattern in spec["input"].items():
        if not re.match(pattern, str(args.get(name, ""))):
            raise ToolError(f"invalid {name}")
    unknown = set(args) - set(spec["input"])
    if unknown:
        raise ToolError(f"unknown fields {sorted(unknown)}")
    order = next((o for o in _orders() if o["order_id"] == args["order_id"]), None)
    if not order or order["user_id"] != session["user_id"]:              # scoped to the logged-in user
        return {"error": "NOT_FOUND"}
    src = order["refund"] if tool == "get_refund_status" else order
    return {k: src.get(k) for k in spec["output"]}                       # minimal output, no PII
