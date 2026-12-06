from backend.agents.core import Agent
from backend.services.demo_data import QUALITY_RANK

class NegotiationAgent(Agent):
    name = "NegotiationAgent"
    def __init__(self, bus): super().__init__(bus); self.tool("negotiate", self.negotiate); self.tool("rank", self.rank)
    def negotiate(self, supplier, qty: int, max_rounds: int = 4) -> dict:
        """Buyer strategy uses PUBLIC info only: open at 88% of list for the coalition volume, concede ~2.5% of list per round."""
        q = supplier.quote(qty); list_u = q["unit_cents"]; offer = list_u; counter = int(list_u * 0.88); rounds = []
        self.send(supplier.name, "request", dict(qty=qty)); self.send(self.name, "inform", dict(initial_offer=list_u))
        for r in range(1, max_rounds + 1):
            self.send(supplier.name, "counter", dict(round=r, counter_unit_cents=counter)); resp = supplier.respond(counter)
            rounds.append(dict(round=r, supplier_offer_before=offer, buyer_counter=counter, supplier_offer_after=resp["unit_cents"], accepted=resp["accept"]))
            self.send(self.name, "accept" if resp["accept"] else "propose", dict(unit_cents=resp["unit_cents"]))
            offer = resp["unit_cents"]
            if resp["accept"]: break
            counter = min(int(counter + list_u * 0.025), offer)
        return dict(supplier=supplier.name, initial_unit_cents=list_u, final_unit_cents=offer, rounds=rounds, closed=rounds[-1]["accepted"], quote=q)
    def rank(self, verified: list[dict]) -> list[dict]:
        elig = [v for v in verified if v["eligible"]]
        if not elig: return []
        lo = min(v["total_cents"] for v in elig)
        for v in elig: v["score"] = round(0.5 * lo / v["total_cents"] + 0.3 * v["reliability"] + 0.2 * (1 - v["lead_days"] / 14), 4)
        return sorted(elig, key=lambda v: -v["score"])
