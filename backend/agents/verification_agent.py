from backend.agents.core import Agent, canon_hash
from backend.allocation.engine import CostModel
from backend.services.demo_data import QUALITY_RANK

class AuditLog:
    """Hash-chained off-chain log; head hash is what gets anchored on-chain."""
    def __init__(self): self.entries, self.head = [], "0x" + "00" * 32
    def add(self, kind, body):
        e = dict(index=len(self.entries), kind=kind, body_hash=canon_hash(body), prev=self.head); e["hash"] = canon_hash(e); self.head = e["hash"]; self.entries.append(e); return e
    def verify(self): 
        prev = "0x" + "00" * 32
        for e in self.entries:
            c = {k: e[k] for k in ("index", "kind", "body_hash", "prev")}
            if e["prev"] != prev or canon_hash(c) != e["hash"]: return False
            prev = e["hash"]
        return True

class VerificationAgent(Agent):
    name = "VerificationAgent"
    def __init__(self, bus, log: AuditLog): super().__init__(bus); self.log = log; self.tool("verify_offer", self.verify_offer); self.tool("check_agreement", self.check_agreement)
    def verify_offer(self, deal: dict, qty: int, req_quality: str, max_days: int, min_reliability: float, reliability: float) -> dict:
        q = deal["quote"]; issues = []
        tiers = list(q["tiers"]); 
        if sorted(tiers) != tiers: issues.append("tier table not ascending")
        if deal["final_unit_cents"] > deal["initial_unit_cents"]: issues.append("final offer above initial offer")
        factor_ok = deal["final_unit_cents"] > 0
        if not factor_ok: issues.append("non-positive price")
        if QUALITY_RANK[q["quality"]] < QUALITY_RANK[req_quality]: issues.append(f"quality {q['quality']} below required {req_quality}")
        if q["lead_days"] > max_days: issues.append(f"lead time {q['lead_days']}d exceeds window {max_days}d")
        if reliability < min_reliability: issues.append(f"reliability {reliability:.0%} below minimum {min_reliability:.0%}")
        goods = qty * deal["final_unit_cents"]; deliv = q["delivery_base_cents"] + q["delivery_per_unit_cents"] * qty
        return dict(supplier=deal["supplier"], eligible=not issues, issues=issues, unit_cents=deal["final_unit_cents"], goods_cents=goods,
                    delivery_cents=deliv, total_cents=goods + deliv, lead_days=q["lead_days"], reliability=reliability, quality=q["quality"])
    def check_agreement(self, agreement: dict, rows: list[dict], caps: dict) -> dict:
        issues = []
        if sum(r["contribution_cents"] for r in rows) != agreement["total_payable_cents"]: issues.append("contributions do not sum to payable total")
        for r in rows:
            c = caps.get(r["member"])
            if c is not None and r["contribution_cents"] > c: issues.append(f"{r['member']} exceeds approved cap")
            if r["saving_cents"] < 0: issues.append(f"{r['member']} pays more than standalone baseline")
        rep = dict(ok=not issues, issues=issues, agreement_hash=canon_hash(agreement)); self.log.add("verification_report", rep); return rep
