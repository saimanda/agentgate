"""Least-privilege identity layer for AI agents.

Every agent has a registered identity with an allow-list of scopes.
Tools never run on ambient permissions: the agent must request a
short-lived, scoped grant first, and every decision is audited.
All data here is synthetic.
"""
import hashlib
import hmac
import json
import os
import time
import uuid

SECRET = os.environ.get("AGENTGATE_SECRET", "demo-only-secret").encode()
GRANT_TTL_SECONDS = 300

# Agent identity registry: who the agent is and what it may ever ask for.
AGENTS = {
    "support-assistant": {
        "description": "Customer support agent for a fictional news subscription service",
        "allowed_scopes": {"read:profile", "write:consent", "write:refund"},
        "approval_required": {"write:refund"},  # high-risk: human in the loop
    }
}

# Scopes that exist in the system but are never delegated to agents.
SCOPE_CATALOGUE = {
    "read:profile": "Read a customer's profile",
    "write:consent": "Change a customer's marketing consent",
    "write:refund": "Issue a refund (requires human approval)",
    "delete:account": "Delete a customer account (humans only)",
}

AUDIT_LOG: list[dict] = []
PENDING_APPROVALS: dict[str, dict] = {}


def audit(agent_id: str, action: str, scope: str, decision: str, detail: str = "") -> dict:
    entry = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "agent": agent_id,
        "action": action,
        "scope": scope,
        "decision": decision,
        "detail": detail,
    }
    AUDIT_LOG.append(entry)
    return entry


def _sign(payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True).encode()
    sig = hmac.new(SECRET, body, hashlib.sha256).hexdigest()[:16]
    return f"{payload['grant_id']}.{sig}"


def issue_grant(agent_id: str, scope: str, reason: str, approved_by: str | None = None) -> dict:
    """Issue a short-lived grant for one scope, if policy allows."""
    agent = AGENTS.get(agent_id)
    if agent is None:
        audit(agent_id, "request_grant", scope, "DENIED", "unknown agent identity")
        return {"status": "denied", "reason": "Unknown agent identity."}
    if scope not in SCOPE_CATALOGUE:
        audit(agent_id, "request_grant", scope, "DENIED", "unknown scope")
        return {"status": "denied", "reason": f"Scope '{scope}' does not exist."}
    if scope not in agent["allowed_scopes"]:
        audit(agent_id, "request_grant", scope, "DENIED", "scope not delegated to agents")
        return {"status": "denied", "reason": f"'{scope}' is never delegated to agents. A human must do this."}
    if scope in agent["approval_required"] and not approved_by:
        approval_id = uuid.uuid4().hex[:8]
        PENDING_APPROVALS[approval_id] = {"agent": agent_id, "scope": scope, "reason": reason}
        audit(agent_id, "request_grant", scope, "PENDING_APPROVAL", reason)
        return {
            "status": "pending_approval",
            "approval_id": approval_id,
            "reason": "High-risk scope. A human reviewer must approve this request.",
        }
    payload = {
        "grant_id": uuid.uuid4().hex[:12],
        "agent": agent_id,
        "scope": scope,
        "expires_at": int(time.time()) + GRANT_TTL_SECONDS,
        "approved_by": approved_by,
    }
    token = _sign(payload)
    audit(agent_id, "request_grant", scope, "GRANTED", reason + (f" (approved by {approved_by})" if approved_by else ""))
    return {"status": "granted", "token": token, "scope": scope, "expires_in_seconds": GRANT_TTL_SECONDS, "_payload": payload}


def check_grant(grants: dict, scope: str) -> tuple[bool, str]:
    """Verify the session holds a valid, unexpired grant for the scope."""
    grant = grants.get(scope)
    if not grant:
        return False, f"No grant for '{scope}'. Request access first."
    payload = grant["_payload"]
    if _sign(payload) != grant["token"]:
        return False, "Grant signature invalid."
    if payload["expires_at"] < time.time():
        return False, f"Grant for '{scope}' expired. Request access again."
    return True, "ok"
