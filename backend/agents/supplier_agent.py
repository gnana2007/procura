from backend.agents.core import Agent
from backend.services.demo_data import DEMO_SUPPLIERS, QUALITY_RANK
from backend.allocation.engine import CostModel

class SimulatedSupplier:
    """SIMULATED supplier. `floor` is private and never emitted; concession is deterministic."""
    def __init__(self, name, d): self.name, self._d = name, d; self._offer = None
    def quote(self, qty):
        d = self._d; ok = [p for mq, p in d["tiers"] if qty >= mq]
        unit = ok[-1] if ok else d["tiers"][0][1]; self._offer = unit
        return dict(supplier=self.name, unit_cents=unit, tiers=d["tiers"], delivery_base_cents=d["delivery_base"], delivery_per_unit_cents=d["delivery_per_unit"],
                    lead_days=d["lead_days"], quality=d["quality"], simulated=True)
    def respond(self, counter_unit):
        d = self._d
        if counter_unit >= self._offer: return dict(accept=True, unit_cents=self._offer)
        gap = self._offer - d["floor"]
        self._offer = max(d["floor"], self._offer - int(gap * d["concede"]) - 1) if gap > 0 else self._offer
        return dict(accept=counter_unit >= self._offer, unit_cents=self._offer)
    def evidence(self): return dict(self._d["evidence"], simulated=True)

class SupplierDiscoveryAgent(Agent):
    name = "SupplierDiscoveryAgent"
    def __init__(self, bus):
        super().__init__(bus); self.suppliers = {n: SimulatedSupplier(n, d) for n, d in DEMO_SUPPLIERS.items()}
        self.tool("discover", self.discover)
    def discover(self, category: str, qty: int) -> list[dict]:
        out = []
        for s in self.suppliers.values():
            q = s.quote(qty); ev = s.evidence()
            out.append(dict(q, reliability=round(ev["ontime"] / ev["completed"], 3), evidence=ev))
        return out
