from statistics import median
from backend.agents.core import Agent
from backend.services.demo_data import DEMO_SUPPLIERS
from backend.allocation.engine import CostModel

class CoalitionAgent(Agent):
    name = "CoalitionAgent"
    def __init__(self, bus):
        super().__init__(bus); self.tool("stage1", self.stage1); self.tool("stage2", self.stage2); self.tool("propose", self.propose)
    def stage1(self, requester: dict, candidates: list[dict]) -> list[dict]:
        """PUBLIC data only: category, zone, delivery window, approximate quantity."""
        out = []
        for c in candidates:
            if c["id"] == requester["id"]: continue
            cat = c["category"] == requester["category"]; zone = c["zone"] == requester["zone"]
            window = min(c["delivery_days"], requester["delivery_days"]) >= 3
            qty_ratio = min(c["qty"], requester["qty"]) / max(c["qty"], requester["qty"])
            score = round(0.4 * cat + 0.25 * zone + 0.15 * window + 0.2 * qty_ratio, 3)
            out.append(dict(id=c["id"], name=c["name"], compatibility=score, product=cat, delivery=zone and window, qty=c["qty"], eligible=bool(cat and zone and window)))
        return sorted(out, key=lambda x: -x["compatibility"])
    def propose(self, members: list[dict]) -> dict:
        total = sum(m["qty"] for m in members)
        tiers = [min(((mq, p) for mq, p in s["tiers"] if total >= mq), key=lambda t: -t[0])[1] for s in DEMO_SUPPLIERS.values()]
        base = [s["delivery_base"] for s in DEMO_SUPPLIERS.values()]; per = [s["delivery_per_unit"] for s in DEMO_SUPPLIERS.values()]
        return dict(total_qty=total, members=[m["id"] for m in members], indicative_unit_cents=int(median(tiers)),
                    indicative_delivery_base_cents=int(median(base)), indicative_delivery_per_unit_cents=int(median(per)),
                    delivery_days=min(m["delivery_days"] for m in members), note="Indicative public-catalogue estimate (SIMULATED)")
    def stage2(self, proposal: dict, clients: list) -> list[dict]:
        res = []
        for c in clients:
            self.send(c.id, "request", dict(kind="feasibility", proposal_total=proposal["total_qty"]))
            r = c.feasibility(proposal); self.send(self.name, "inform", r); res.append(r)
        return res
