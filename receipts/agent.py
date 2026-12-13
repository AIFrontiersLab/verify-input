"""Guard each operation before constructing the tool request."""
from dataclasses import asdict

from demo import decide
from .contracts import Claim, Lookup, verify_result
from .documents import ContractError
from .tool import ReceiptTool, ToolError

POLICY = {
    "guard": "required-input",
    "field": "input_present",
    "operation": "invoke a typed tool",
    "recovery": "request missing input",
}


def evaluate(row, request, policy, tool: ReceiptTool):
    event = {"row": row, "called": False}
    if not isinstance(request, dict):
        return dict(event, status="invalid", reason="expected request object")
    decision = decide(request, policy)
    event.update(decision)
    if decision["decision"] == "block":
        return dict(event, status="blocked", reason=decision["next"])
    try:
        query = Lookup(request["input"].strip())
        if set(request) - {"input", "currency", "cents"}:
            raise ContractError("unexpected request fields")
        claim = Claim(request.get("currency"), request.get("cents"))
    except ContractError as exc:
        return dict(event, status="invalid", reason=str(exc))

    event.update(called=True, key=query.key, claim=asdict(claim))
    try:
        receipt = tool.lookup(query)
        verify_result(query, receipt)
    except (ToolError, ContractError) as exc:
        return dict(event, status="error", reason=str(exc))

    event["receipt"] = asdict(receipt)
    if receipt.currency != claim.currency:
        return dict(event, status="review", reason="currency mismatch")
    delta = claim.cents - receipt.cents
    if delta:
        return dict(event, status="review", reason=f"claim minus receipt {delta:+d} cents",
                    delta_cents=delta)
    return dict(event, status="matched", reason="amount and currency agree", delta_cents=0)


def reconcile(requests, policy, tool: ReceiptTool):
    if policy != POLICY:
        raise ContractError("unexpected lesson policy")
    if not isinstance(requests, list) or not requests:
        raise ContractError("expected nonempty request array")
    events = [evaluate(i, request, policy, tool) for i, request in enumerate(requests, 1)]
    return {
        "events": events,
        "calls": sum(event["called"] for event in events),
        "matched": sum(event["status"] == "matched" for event in events),
    }
