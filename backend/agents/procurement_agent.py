"""Business Procurement Agent + BusinessClient. BusinessClient is the PRIVACY BOUNDARY: its private profile is name-mangled,
never serialised, and only coarse decisions (approve/reject/conditional) leave it. In production each client runs on the
business's own infrastructure and speaks to the coordinator over an authenticated API."""
from backend.agents.core import Agent, canon_hash
from backend.services import llm

class BusinessClient:
    def __init__(self, bid: str, cfg: dict):
        self.id, self.name, self.wallet_env = bid, cfg["name"], cfg["wallet_env"]
        self._pub = dict(category=cfg["category"], zone=cfg["zone"], qty=cfg["qty"], delivery_days=cfg["delivery_days"], quality=cfg["quality"])
        self.__priv = dict(cfg["private"]); self.privacy = dict(cfg["privacy"]); self.approved_hash = None
    # ---- tier 1: public ----
    def public_profile(self) -> dict: return dict(id=self.id, name=self.name, **self._pub)
    # ---- tier 2: shared only with permission ----
    def baseline_for_allocation(self) -> int | None:
        if not self.privacy["share_baseline_for_allocation"]: return None
        p = self.__priv; q = self._pub["qty"]
        goods = q * p["baseline_unit_cents"] + p["own_delivery_cents"]; return goods + (goods * p["tax_bps"] + 5000) // 10000
    def approved_cap_cents(self) -> int | None: return self.__priv["budget_cents"] if self.privacy["share_baseline_for_allocation"] else None
    # ---- tier 3: strictly private; only decisions leave ----
    def feasibility(self, proposal: dict) -> dict:
        p = self.__priv; q = self._pub["qty"]
        unit_ok = proposal["indicative_unit_cents"] <= p["max_unit_cents"]
        est = q * proposal["indicative_unit_cents"] + q * proposal["indicative_delivery_per_unit_cents"] + proposal["indicative_delivery_base_cents"] * q // proposal["total_qty"]
        est += (est * p["tax_bps"] + 5000) // 10000
        if unit_ok and est <= p["budget_cents"]: return dict(member=self.id, status="approved")
        return dict(member=self.id, status="rejected", reason="local constraints not met")   # no thresholds disclosed
    def review_commitment(self, row: dict, agreement_hash: str, human_decision: bool) -> dict:
        """Local checks + explicit human decision. An LLM can never produce human_decision."""
        p = self.__priv; ok = row["contribution_cents"] <= p["budget_cents"] and row["contribution_cents"] <= (self.baseline_for_allocation() or 10**12)
        if human_decision and ok: self.approved_hash = agreement_hash
        return dict(member=self.id, approved=bool(human_decision and ok), local_checks_passed=ok, agreement_hash=agreement_hash)

class ProcurementAgent(Agent):
    name = "ProcurementAgent"
    def __init__(self, bus): super().__init__(bus); self.tool("extract", llm.extract_request)
    def understand(self, text: str):
        (req, engine) = self.call("extract", "Extract structured procurement request", lambda o: f"Parsed via {o[1]}: {o[0]['quantity']} x {o[0]['category']} within {o[0]['delivery_days']}d", text=text)
        return req, engine
