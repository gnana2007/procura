"""ProcuraSession: runs the 14-step workflow by composing the agents. Deterministic code does every financial/eligibility
decision; the LLM (if configured) only extracts text and writes explanations."""
from __future__ import annotations
import time
from backend.agents.core import Bus, canon_hash
from backend.agents.procurement_agent import BusinessClient, ProcurementAgent
from backend.agents.coalition_agent import CoalitionAgent
from backend.agents.supplier_agent import SupplierDiscoveryAgent
from backend.agents.negotiation_agent import NegotiationAgent
from backend.agents.verification_agent import VerificationAgent, AuditLog
from backend.agents.settlement_agent import SettlementAgent
from backend.allocation import engine as AL
from backend.services import llm
from backend.services.chain import ChainAdapter
from backend.services.demo_data import DEMO_BUSINESSES
from federated.training.run_federated import run as run_fl, run_multi_seed

REQUEST_TEXT = "I need 300 packaging boxes, with delivery within seven days. The quality must meet the specified standard."

class ProcuraSession:
    def __init__(self, chain: ChainAdapter | None = None):
        self.bus, self.log = Bus(), AuditLog()
        self.clients = {k: BusinessClient(k, v) for k, v in DEMO_BUSINESSES.items()}
        self.chain = chain or ChainAdapter(); self.s: dict = {}
        self.proc, self.coal, self.sup = ProcurementAgent(self.bus), CoalitionAgent(self.bus), SupplierDiscoveryAgent(self.bus)
        self.neg, self.ver, self.set = NegotiationAgent(self.bus), VerificationAgent(self.bus, self.log), SettlementAgent(self.bus, self.chain)

    # steps 2-3
    def submit_request(self, requester="greenpack", text=REQUEST_TEXT):
        req, engine = self.proc.understand(text); req["requester"] = requester
        self.s.update(request=req, llm_engine=engine); self.log.add("request_parsed", req); return req

    # steps 4-6
    def form_coalition(self):
        me = self.clients[self.s["request"]["requester"]].public_profile()
        pubs = [c.public_profile() for c in self.clients.values()]
        s1 = self.coal.call("stage1", "Public compatibility matching", lambda o: f"{sum(x['eligible'] for x in o)} of {len(o)} candidates compatible", requester=me, candidates=pubs)
        eligible = [x["id"] for x in s1 if x["eligible"]]; members = [me] + [p for p in pubs if p["id"] in eligible]
        proposal = self.coal.call("propose", "Build coalition proposal", lambda o: f"{o['total_qty']} units across {len(o['members'])} members", members=members)
        s2 = self.coal.call("stage2", "Private feasibility check (local agents)", lambda o: ", ".join(f"{r['member']}:{r['status']}" for r in o),
                            proposal=proposal, clients=[self.clients[m["id"]] for m in members])
        ok = [r["member"] for r in s2 if r["status"] == "approved"]
        final = [m for m in members if m["id"] in ok]
        if len(final) < 2: raise RuntimeError("coalition infeasible after private checks")
        proposal = self.coal.propose(final)
        self.s.update(discovery=s1, feasibility=s2, coalition=dict(members=[m["id"] for m in final], total_qty=proposal["total_qty"], proposal=proposal))
        self.log.add("coalition_formed", self.s["coalition"]); return self.s["coalition"]

    # step 7
    def federated(self, rounds=20, multi_seed=False):
        r = run_fl(rounds=rounds); r.pop("global_params", None)
        if multi_seed: r["multi_seed"] = run_multi_seed()
        self.s["federated"] = r; self.log.add("federated_result", r["summary"])
        self.bus.log(agent="FederatedService", task="FedAvg training", tool="flower-compatible clients", status="ok", result=str(r["summary"])[:200], explanation="3 clients trained locally; only parameter vectors were aggregated")
        return r

    # steps 8-9
    def negotiate(self):
        qty = self.s["coalition"]["total_qty"]; req = self.s["request"]
        disc = self.sup.call("discover", "Search registered suppliers (SIMULATED)", lambda o: f"{len(o)} suppliers quoted", category=req["category"], qty=qty)
        deals, verified = [], []
        max_days = min(self.clients[m].public_profile()["delivery_days"] for m in self.s["coalition"]["members"])
        for d in disc:
            deal = self.neg.call("negotiate", f"Negotiate with {d['supplier']}", lambda o: f"{o['initial_unit_cents']}c -> {o['final_unit_cents']}c in {len(o['rounds'])} rounds", supplier=self.sup.suppliers[d["supplier"]], qty=qty)
            v = self.ver.call("verify_offer", f"Verify {d['supplier']} offer", lambda o: "eligible" if o["eligible"] else "; ".join(o["issues"]),
                              deal=deal, qty=qty, req_quality=req["quality"], max_days=max_days, min_reliability=0.8, reliability=d["reliability"])
            deals.append(deal); verified.append(v)
        ranked = self.neg.call("rank", "Rank eligible offers", lambda o: f"best: {o[0]['supplier']}" if o else "none eligible", verified=verified)
        if not ranked: raise RuntimeError("no eligible supplier")
        best = ranked[0]; text, eng = llm.explain_selection(dict(supplier=best["supplier"], unit_cents=best["unit_cents"], total_cents=best["total_cents"], delivery_days=best["lead_days"], reliability=best["reliability"]))
        self.s.update(suppliers=disc, deals=deals, verification=verified, ranking=ranked, selected=best, selection_explanation=dict(text=text, engine=eng))
        self.log.add("supplier_selected", dict(best=best, explanation=text)); return best

    # step 10
    def allocate(self, method="shapley"):
        deal = next(d for d in self.s["deals"] if d["supplier"] == self.s["selected"]["supplier"]); q = deal["quote"]; qty = self.s["coalition"]["total_qty"]
        listed = [p for mq, p in q["tiers"] if qty >= mq][-1]; f = deal["final_unit_cents"] / listed
        tiers = tuple((mq, round(p * f)) for mq, p in q["tiers"]); tiers = tuple((mq, deal["final_unit_cents"] if p == round(listed * f) else p) for mq, p in tiers)
        model = AL.CostModel(tiers, q["delivery_base_cents"], q["delivery_per_unit_cents"], tax_bps=800)
        members = []
        for mid in self.s["coalition"]["members"]:
            c = self.clients[mid]; b = c.baseline_for_allocation()
            if b is None: raise RuntimeError(f"{mid} has not permitted baseline sharing; cannot compute savings")
            members.append(AL.Member(mid, c.public_profile()["qty"], b, c.approved_cap_cents()))
        allr = AL.compare_methods(model, members); chosen = allr[method]
        agreement = dict(method=method, supplier=deal["supplier"], total_payable_cents=chosen["total_payable_cents"], rows=chosen["rows"], input_hash=AL.input_hash(model, members, method))
        agreement["agreement_hash"] = canon_hash(agreement)
        self.s.update(allocation=dict(chosen=chosen, all=allr, explain={m: AL.explain(m) for m in AL.METHODS}, agreement=agreement, _model=model, _members=members))
        self.bus.log(agent="SettlementAgent", task="Fair allocation", tool="allocation.engine", status="ok", result=f"{method}: payable {chosen['total_payable_cents']}c, savings {chosen['total_savings_cents']}c", explanation=AL.explain(method))
        self.log.add("allocation", agreement); return chosen

    def challenge(self):
        a = self.s["allocation"]; return AL.verify_allocation(a["_model"], a["_members"], a["chosen"])

    # step 11
    def approvals(self, decisions: dict):
        a = self.s["allocation"]; ag = a["agreement"]; caps = {m.id: m.max_total_cents for m in a["_members"]}
        rep = self.ver.call("check_agreement", "Check agreement vs approved constraints", lambda o: "ok" if o["ok"] else "; ".join(o["issues"]), agreement=ag, rows=a["chosen"]["rows"], caps=caps)
        res = [self.clients[r["member"]].review_commitment(r, ag["agreement_hash"], decisions.get(r["member"], False)) for r in a["chosen"]["rows"]] if rep["ok"] else []
        self.s["approvals"] = res; self.s["verification_report"] = rep; self.log.add("approvals", res)
        self.s["settlement"] = self.set.new_state()
        if res and all(r["approved"] for r in res): self.s["settlement"]["stage"] = "human_approved"
        return res

    # steps 12-13
    def settle(self, deliver=True):
        st = self.s["settlement"]; ag = self.s["allocation"]["agreement"]; rows = self.s["allocation"]["chosen"]["rows"]
        if st["stage"] != "human_approved": st["blocked"] = "approvals incomplete"; return st
        aid = canon_hash(dict(agreement=ag["agreement_hash"], nonce=time.time_ns())); self.s["agreement_id"] = aid
        wallets = {r["member"]: self.chain.address_of(r["member"]) for r in rows}
        self.set.call("commit", "Commit agreement on-chain", lambda o: o["stage"], st=st, aid=aid, agreement_hash=ag["agreement_hash"], approvals=self.s["approvals"], wallets=wallets)
        if st["stage"] == "onchain_committed":
            self.set.call("fund", "Create & fund escrow", lambda o: o["stage"], st=st, aid=aid, supplier_addr=self.chain.address_of("supplier") or self.chain.address_of("verifier"),
                          verifier_addr=self.chain.address_of("verifier"), rows=rows, wallets=wallets, deadline=int(time.time()) + 7 * 86400)
        if deliver and st["stage"] == "escrow_funded":
            evidence = canon_hash(dict(note="SIMULATED delivery note", agreement=ag["agreement_hash"]))
            self.set.call("deliver", "Verifier submits delivery evidence", lambda o: o["stage"], st=st, aid=aid, evidence_hash=evidence)
            if st["stage"] == "delivery_verified": self.set.call("release", "Members confirm; release escrow", lambda o: o["stage"], st=st, aid=aid, member_ids=[r["member"] for r in rows])
        self.log.add("settlement", dict(stage=st["stage"], blocked=st["blocked"], txs=[s.get("tx_hash") for s in st["steps"]])); return st

    # step 14
    def report(self):
        a = self.s["allocation"]; c = a["chosen"]
        return dict(simulated_notice="Demo with FICTIONAL businesses, SIMULATED suppliers and SYNTHETIC data. Amounts are not real money.",
            request=self.s["request"], llm_engine=self.s["llm_engine"], coalition=self.s["coalition"], supplier=self.s["selected"], selection_explanation=self.s["selection_explanation"],
            costs=dict(individual_baselines={r["member"]: r["baseline_cents"] for r in c["rows"]}, baseline_total_cents=c["baseline_total_cents"], collective_cents=c["total_payable_cents"], total_savings_cents=c["total_savings_cents"]),
            contributions=c["rows"], method=c["method"], subsidies=c["subsidies"], fairness=c["fairness"], federated=self.s.get("federated", {}).get("summary"),
            settlement=dict(stage=self.s["settlement"]["stage"], blocked=self.s["settlement"]["blocked"], transactions=[{k: v for k, v in s.items() if k in ("step", "status", "tx_hash", "contract", "block", "error")} for s in self.s["settlement"]["steps"]]),
            audit=dict(entries=len(self.log.entries), head=self.log.head, chain_valid=self.log.verify()))

    def snapshot(self):   # JSON-safe view for the API (strips private/internal objects)
        out = {k: v for k, v in self.s.items() if k != "allocation"}
        if "allocation" in self.s: out["allocation"] = {k: v for k, v in self.s["allocation"].items() if not k.startswith("_")}
        out["activity"] = self.bus.activity; out["messages"] = [vars(m) for m in self.bus.messages]; out["audit"] = self.log.entries; out["chain"] = self.chain.info(); return out
