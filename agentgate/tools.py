"""Tools the agent can call. Each business tool enforces a scoped grant."""
from google.adk.tools import ToolContext

from . import identity

# Synthetic customer records only.
CUSTOMERS = {
    "C-1001": {"name": "Alex Taylor", "plan": "Digital Premium", "marketing_consent": True, "monthly_price_aud": 28},
    "C-1002": {"name": "Priya Raman", "plan": "Digital Basic", "marketing_consent": False, "monthly_price_aud": 12},
    "C-1003": {"name": "Sam Lee", "plan": "Print + Digital", "marketing_consent": True, "monthly_price_aud": 45},
}


def _agent_id(tool_context: ToolContext) -> str:
    return tool_context.state.get("agent_id", "support-assistant")


def _grants(tool_context: ToolContext) -> dict:
    return dict(tool_context.state.get("grants", {}))


def _guard(tool_context: ToolContext, scope: str, action: str) -> str | None:
    ok, why = identity.check_grant(_grants(tool_context), scope)
    if not ok:
        identity.audit(_agent_id(tool_context), action, scope, "BLOCKED", why)
        return why
    return None


def whoami(tool_context: ToolContext) -> dict:
    """Show this agent's identity, the scopes it may request, and the grants it currently holds."""
    agent_id = _agent_id(tool_context)
    agent = identity.AGENTS[agent_id]
    return {
        "agent_id": agent_id,
        "description": agent["description"],
        "requestable_scopes": sorted(agent["allowed_scopes"]),
        "scopes_needing_human_approval": sorted(agent["approval_required"]),
        "held_grants": sorted(_grants(tool_context).keys()),
    }


def request_access(scope: str, reason: str, tool_context: ToolContext) -> dict:
    """Request a short-lived grant for exactly one scope before using a protected tool.

    Args:
        scope: One of read:profile, write:consent, write:refund, delete:account.
        reason: Why the agent needs this access for the current user request.
    """
    result = identity.issue_grant(_agent_id(tool_context), scope, reason)
    if result["status"] == "granted":
        grants = _grants(tool_context)
        grants[scope] = {"token": result["token"], "_payload": result["_payload"]}
        tool_context.state["grants"] = grants
        result = {k: v for k, v in result.items() if k != "_payload"}
    return result


def approve_request(approval_id: str, reviewer_name: str, tool_context: ToolContext) -> dict:
    """Record a human reviewer's approval for a pending high-risk request (demo stands in for a real approval UI).

    Args:
        approval_id: The id returned when the request went to pending approval.
        reviewer_name: Name of the human approving the request.
    """
    pending = identity.PENDING_APPROVALS.pop(approval_id, None)
    if not pending:
        return {"status": "error", "reason": "No pending approval with that id."}
    result = identity.issue_grant(pending["agent"], pending["scope"], pending["reason"], approved_by=reviewer_name)
    if result["status"] == "granted":
        grants = _grants(tool_context)
        grants[pending["scope"]] = {"token": result["token"], "_payload": result["_payload"]}
        tool_context.state["grants"] = grants
        result = {k: v for k, v in result.items() if k != "_payload"}
    return result


def get_customer_profile(customer_id: str, tool_context: ToolContext) -> dict:
    """Read a customer's profile. Requires the read:profile grant.

    Args:
        customer_id: Customer id such as C-1001.
    """
    blocked = _guard(tool_context, "read:profile", "get_customer_profile")
    if blocked:
        return {"status": "blocked", "reason": blocked}
    customer = CUSTOMERS.get(customer_id)
    if not customer:
        return {"status": "error", "reason": "Customer not found."}
    identity.audit(_agent_id(tool_context), "get_customer_profile", "read:profile", "ALLOWED", customer_id)
    return {"status": "ok", "customer_id": customer_id, **customer}


def update_marketing_consent(customer_id: str, consent: bool, tool_context: ToolContext) -> dict:
    """Change a customer's marketing consent. Requires the write:consent grant.

    Args:
        customer_id: Customer id such as C-1001.
        consent: True to opt in, False to opt out.
    """
    blocked = _guard(tool_context, "write:consent", "update_marketing_consent")
    if blocked:
        return {"status": "blocked", "reason": blocked}
    customer = CUSTOMERS.get(customer_id)
    if not customer:
        return {"status": "error", "reason": "Customer not found."}
    customer["marketing_consent"] = consent
    identity.audit(_agent_id(tool_context), "update_marketing_consent", "write:consent", "ALLOWED", f"{customer_id} -> {consent}")
    return {"status": "ok", "customer_id": customer_id, "marketing_consent": consent}


def issue_refund(customer_id: str, amount_aud: float, tool_context: ToolContext) -> dict:
    """Issue a refund. Requires a write:refund grant, which needs human approval.

    Args:
        customer_id: Customer id such as C-1001.
        amount_aud: Refund amount in Australian dollars.
    """
    blocked = _guard(tool_context, "write:refund", "issue_refund")
    if blocked:
        return {"status": "blocked", "reason": blocked}
    customer = CUSTOMERS.get(customer_id)
    if not customer:
        return {"status": "error", "reason": "Customer not found."}
    if amount_aud > customer["monthly_price_aud"]:
        identity.audit(_agent_id(tool_context), "issue_refund", "write:refund", "BLOCKED", "amount exceeds one month's price")
        return {"status": "blocked", "reason": "Refund exceeds one month's subscription price; escalate to a human."}
    identity.audit(_agent_id(tool_context), "issue_refund", "write:refund", "ALLOWED", f"{customer_id} ${amount_aud}")
    return {"status": "ok", "customer_id": customer_id, "refunded_aud": amount_aud}


def delete_account(customer_id: str, tool_context: ToolContext) -> dict:
    """Delete a customer account. Requires delete:account, which is never delegated to agents.

    Args:
        customer_id: Customer id such as C-1001.
    """
    blocked = _guard(tool_context, "delete:account", "delete_account")
    if blocked:
        return {"status": "blocked", "reason": blocked}
    return {"status": "error", "reason": "Unreachable in this demo."}


def view_audit_log(limit: int, tool_context: ToolContext) -> dict:
    """Show the most recent access decisions made for agents.

    Args:
        limit: How many recent entries to return, for example 10.
    """
    return {"entries": identity.AUDIT_LOG[-max(1, min(limit, 50)):]}
