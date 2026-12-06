"""End-to-end offline demo: python scripts/demo.py   (blockchain steps run only if a chain is configured; otherwise they are reported as not_executed)"""
import json, sys
sys.path.insert(0, ".")
from backend.services.orchestrator import ProcuraSession
s = ProcuraSession()
s.submit_request(); s.form_coalition(); s.federated(rounds=20); s.negotiate(); s.allocate("shapley")
print("challenge:", s.challenge())
s.approvals({"greenpack": True, "urbancart": True, "freshbox": True}); s.settle()
print(json.dumps(s.report(), indent=1, default=str))
print("\nAGENT ACTIVITY"); [print(f"  {a['agent']:24} {a['tool']:12} {a['status']:6} {a['explanation'][:90]}") for a in s.bus.activity]
