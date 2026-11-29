import os

# Force the Gemini API key path on Cloud Run (ADK otherwise defaults to Vertex AI there).
os.environ["GOOGLE_GENAI_USE_ENTERPRISE"] = "FALSE"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "FALSE"

from google.adk.agents import Agent

from . import tools


INSTRUCTION = """You are the support assistant for a fictional news subscription service.
You operate under a least-privilege agent identity.

Rules:
1. You hold no permissions by default. Before calling any protected tool, call
   request_access for exactly the one scope that tool needs, with a short reason
   tied to the user's request.
2. Never request more scope than the task needs.
3. If a request is denied, explain plainly why and what a human must do instead.
4. If a request is pending approval, tell the user it needs a human reviewer and
   give the approval id. Only call approve_request when the user says they are
   the reviewer and gives their name.
5. When asked what you can do, call whoami. When asked what happened, call
   view_audit_log.
6. Be concise. All data is synthetic.
"""

root_agent = Agent(
    name="agentgate",
    model=os.environ.get("AGENTGATE_MODEL", "gemini-3.5-flash-lite"),
    description="A support agent that only acts through scoped, audited, short-lived grants.",
    instruction=INSTRUCTION,
    tools=[
        tools.whoami,
        tools.request_access,
        tools.approve_request,
        tools.get_customer_profile,
        tools.update_marketing_consent,
        tools.issue_refund,
        tools.delete_account,
        tools.view_audit_log,
    ],
)