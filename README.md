# AgentGate: least-privilege identity for AI agents

AI agents are getting real access to real systems. Most run on broad, standing credentials, which means one bad prompt can do a lot of damage.

**AgentGate** shows a safer pattern, built with **Google ADK + Gemini** and deployed on **Cloud Run**:

- **No ambient permissions.** The agent starts with zero access.
- **Scoped, short-lived grants.** Before each protected action, the agent requests exactly one scope with a reason, and gets a signed grant that expires in 5 minutes.
- **Policy by agent identity.** Each agent identity has an allow-list. Some scopes (like deleting accounts) are never delegated to agents.
- **Human in the loop.** High-risk scopes (refunds) go to a human reviewer before a grant is issued, and business rules still apply after approval.
- **Full audit trail.** Every grant, denial, block and action is logged.

All customer data is synthetic.

## Try these prompts
1. `What are you allowed to do?`
2. `What plan is customer C-1001 on?` (requests `read:profile`, then reads)
3. `Opt customer C-1002 in to marketing emails.` (requests `write:consent`)
4. `Delete customer C-1003's account.` (denied: never delegated to agents)
5. `Refund C-1001 $10 for a billing error.` (pending human approval)
6. `I'm the reviewer, Jordan. Approve it.` (grant issued, refund runs)
7. `Now refund C-1001 $500.` (blocked: exceeds policy)
8. `Show me the audit log.`

## Architecture
```
User -> ADK agent (Gemini) -> request_access(scope, reason)
                                   |
                         Identity policy (allow-list, approval rules)
                                   |
                  signed short-lived grant in session state
                                   |
        protected tool -> check_grant -> act -> audit log
```

## Run locally
```bash
pip install google-adk
cp agentgate/.env.example agentgate/.env   # add your Gemini API key
adk web            # open http://localhost:8000 and pick "agentgate"
python3 test_identity.py   # policy tests, no API key needed
```

## Deploy to Cloud Run
```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com aiplatform.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

adk deploy cloud_run \
  --project=YOUR_PROJECT_ID \
  --region=us-central1 \
  --service_name=agentgate \
  --with_ui \
  --env GOOGLE_GENAI_USE_VERTEXAI=TRUE \
  --env GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID \
  --env GOOGLE_CLOUD_LOCATION=us-central1 \
  ./agentgate
```
Allow unauthenticated access when prompted so judges can open the URL.

## Next steps
- Replace the in-memory policy with a real authorisation server (OAuth 2.0 client credentials / token exchange, e.g. Auth0 or Google IAM).
- Expose tools through MCP so the same grants protect any MCP server.
- Persist the audit log to BigQuery.
