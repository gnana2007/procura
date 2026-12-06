from backend.services.orchestrator import ProcuraSession
from backend.services.chain import ChainAdapter

def run(method="shapley", approve=True):
    s = ProcuraSession(chain=ChainAdapter()); s.submit_request(); s.form_coalition(); s.federated(rounds=6); s.negotiate(); s.allocate(method)
    s.approvals({k: approve for k in ("greenpack", "urbancart", "freshbox")}); s.settle(); return s

def test_outsider_excluded_publicly_and_private_data_not_in_state():
    s = run(); assert "outsider" not in s.s["coalition"]["members"]
    blob = repr(s.snapshot()); 
    for secret in ("max_unit_cents", "budget_cents", "floor"): assert secret not in blob, secret

def test_allocation_matches_verified_quote():
    s = run(); a = s.s["allocation"]; sel = s.s["selected"]
    gross = sel["goods_cents"] + sel["delivery_cents"]
    assert a["chosen"]["cost_breakdown"]["goods"] == sel["goods_cents"] and a["chosen"]["cost_breakdown"]["delivery"] == sel["delivery_cents"]
    assert a["chosen"]["total_payable_cents"] == gross + a["chosen"]["cost_breakdown"]["tax"]

def test_all_methods_feasible_and_balanced():
    s = run()
    for m, r in s.s["allocation"]["all"].items(): assert r["feasible"], (m, r["violations"])

def test_no_approval_means_no_chain_step_and_no_fake_hash():
    s = run(approve=False); st = s.s["settlement"]
    assert st["stage"] == "proposed" and st["blocked"] == "approvals incomplete" and not st["steps"]

def test_unconfigured_chain_never_invents_tx_hash():
    s = run(); steps = s.s["settlement"]["steps"]
    assert steps and all(x["tx_hash"] is None and x["status"] == "not_executed" for x in steps)
    assert s.s["settlement"]["stage"] == "human_approved"

def test_audit_chain_tamper_detected():
    s = run(); assert s.log.verify(); s.log.entries[1]["body_hash"] = "0xdead"; assert not s.log.verify()
