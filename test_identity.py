import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from agentgate import tools, identity

class Ctx:
    def __init__(self): self.state = {}

c = Ctx()
assert tools.get_customer_profile("C-1001", c)["status"] == "blocked"
assert tools.request_access("read:profile", "user asked for plan", c)["status"] == "granted"
assert tools.get_customer_profile("C-1001", c)["plan"] == "Digital Premium"
assert tools.request_access("delete:account", "user asked", c)["status"] == "denied"
assert tools.delete_account("C-1001", c)["status"] == "blocked"
p = tools.request_access("write:refund", "billing error", c)
assert p["status"] == "pending_approval"
assert tools.issue_refund("C-1001", 10, c)["status"] == "blocked"
assert tools.approve_request(p["approval_id"], "Jordan", c)["status"] == "granted"
assert tools.issue_refund("C-1001", 10, c)["status"] == "ok"
assert tools.issue_refund("C-1001", 500, c)["status"] == "blocked"
print(tools.whoami(c))
for e in tools.view_audit_log(20, c)["entries"]: print(e["decision"], e["action"], e["scope"])
print("ALL TESTS PASSED")
