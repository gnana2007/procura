from backend.agents.core import Agent, canon_hash
from backend.services.chain import ChainAdapter, USD

LIFECYCLE = ["proposed", "human_approved", "onchain_committed", "escrow_funded", "delivery_verified", "payment_released"]

class SettlementAgent(Agent):
    name = "SettlementAgent"
    def __init__(self, bus, chain: ChainAdapter):
        super().__init__(bus); self.chain = chain; self.tool("commit", self.commit); self.tool("fund", self.fund)
        self.tool("deliver", self.deliver); self.tool("release", self.release)
    def new_state(self): return dict(stage="proposed", steps=[], blocked=None)
    def _record(self, st, step, res): st["steps"].append(dict(step=step, **res)); return res
    def commit(self, st, aid, agreement_hash, approvals, wallets):
        """Gate: every member must have approved the exact hash (human decision) before anything touches the chain."""
        if not all(a["approved"] and a["agreement_hash"] == agreement_hash for a in approvals): st["blocked"] = "missing human approval"; return st
        st["stage"] = "human_approved"; ids = self.chain.b32(aid); ah = self.chain.b32(agreement_hash)
        r = self._record(st, "createCoalition", self.chain.tx("CoalitionRegistry", "createCoalition", ids, list(wallets.values()), ah))
        if r["status"] != "confirmed": st["blocked"] = r["error"]; return st
        for m in approvals:
            r = self._record(st, f"approve[{m['member']}]", self.chain.tx("CoalitionRegistry", "approve", ids, ah, who=m["member"]))
            if r["status"] != "confirmed": st["blocked"] = f"{m['member']}: {r['error']}"; return st
        st["stage"] = "onchain_committed"; return st
    def fund(self, st, aid, supplier_addr, verifier_addr, rows, wallets, deadline, dispute_window=60):
        ids = self.chain.b32(aid); wl = list(wallets.values())
        r = self._record(st, "createEscrow", self.chain.tx("ProcurementEscrow", "createEscrow", ids, supplier_addr, verifier_addr, deadline, dispute_window, wl, [USD(x["contribution_cents"]) for x in rows]))
        if r["status"] != "confirmed": st["blocked"] = r["error"]; return st
        for x in rows:
            r = self._record(st, f"fund[{x['member']}]", self.chain.tx("ProcurementEscrow", "fund", ids, who=x["member"], value=USD(x["contribution_cents"])))
            if r["status"] != "confirmed": st["blocked"] = f"{x['member']}: {r['error']}"; return st
        st["stage"] = "escrow_funded"; return st
    def deliver(self, st, aid, evidence_hash):
        r = self._record(st, "submitDeliveryEvidence", self.chain.tx("ProcurementEscrow", "submitDeliveryEvidence", self.chain.b32(aid), self.chain.b32(evidence_hash), who="verifier"))
        if r["status"] == "confirmed": st["stage"] = "delivery_verified"
        else: st["blocked"] = r["error"]
        return st
    def release(self, st, aid, member_ids):
        for m in member_ids:
            r = self._record(st, f"confirmReceipt[{m}]", self.chain.tx("ProcurementEscrow", "confirmReceipt", self.chain.b32(aid), who=m))
            if r["status"] != "confirmed": st["blocked"] = r["error"]; return st
        r = self._record(st, "release", self.chain.tx("ProcurementEscrow", "release", self.chain.b32(aid)))
        if r["status"] == "confirmed": st["stage"] = "payment_released"
        else: st["blocked"] = r["error"]
        return st
