"""Fair Allocation Engine. All money is integer cents; Shapley uses exact Fractions.
Three methods: proportional, marginal, shapley. Every result is reproducible from
`inputs` (canonical-JSON hashed) and can be re-verified with `verify_allocation`."""
from __future__ import annotations
import hashlib, itertools, json
from dataclasses import dataclass, asdict
from fractions import Fraction
from math import factorial
from typing import Optional

METHODS = ("proportional", "marginal", "shapley")

@dataclass(frozen=True)
class Member:
    id: str
    qty: int
    baseline_cents: int                 # all-in cost if buying alone (shared with allocation engine by permission)
    max_total_cents: Optional[int] = None  # member's approved cap (checked locally in production)

@dataclass(frozen=True)
class CostModel:
    """Cost of buying `qty` units together. tiers = ((min_qty, unit_cents), ...)."""
    tiers: tuple
    delivery_base_cents: int = 0
    delivery_per_unit_cents: int = 0
    tax_bps: int = 0
    fee_cents: int = 0                  # explicit, visible fee (default none)

    def unit_cents(self, qty: int) -> int:
        price = self.tiers[0][1]
        for mq, p in self.tiers:
            if qty >= mq: price = p
        return price

    def breakdown(self, qty: int) -> dict:
        if qty <= 0: return dict(goods=0, delivery=0, tax=0, fee=0, total=0)
        goods = qty * self.unit_cents(qty)
        delivery = self.delivery_base_cents + self.delivery_per_unit_cents * qty
        tax = (((goods + delivery) * self.tax_bps) + 5000) // 10000
        total = goods + delivery + tax + self.fee_cents
        return dict(goods=goods, delivery=delivery, tax=tax, fee=self.fee_cents, total=total)

    def cost(self, qty: int) -> int:
        return self.breakdown(qty)["total"]

def _round_to_total(shares: list[Fraction], total: int) -> list[int]:
    """Largest-remainder rounding so integer shares sum exactly to total."""
    floors = [int(s // 1) for s in shares]
    rem = total - sum(floors)
    order = sorted(range(len(shares)), key=lambda i: (-(shares[i] - floors[i]), i))
    for i in order[:rem]: floors[i] += 1
    return floors

def _weights_to_shares(weights: list[Fraction], total: int) -> list[Fraction]:
    s = sum(weights)
    if s == 0: weights, s = [Fraction(1)] * len(weights), Fraction(len(weights))
    return [Fraction(total) * w / s for w in weights]

def _subset_cost(model: CostModel, members: list[Member], idx: tuple) -> int:
    return model.cost(sum(members[i].qty for i in idx))

def shapley_shares(model: CostModel, members: list[Member]) -> list[Fraction]:
    n = len(members); out = [Fraction(0)] * n
    for i in range(n):
        others = [j for j in range(n) if j != i]
        for k in range(n):
            w = Fraction(factorial(k) * factorial(n - k - 1), factorial(n))
            for S in itertools.combinations(others, k):
                out[i] += w * (_subset_cost(model, members, S + (i,)) - _subset_cost(model, members, S))
    return out

def marginal_weights(model: CostModel, members: list[Member]) -> list[Fraction]:
    n = len(members); full = tuple(range(n)); c_all = _subset_cost(model, members, full)
    return [Fraction(c_all - _subset_cost(model, members, tuple(j for j in full if j != i))) for i in full]

def _raw_shares(method: str, model: CostModel, members: list[Member], total: int) -> list[Fraction]:
    if method == "proportional": return _weights_to_shares([Fraction(m.qty) for m in members], total)
    if method == "marginal": return _weights_to_shares(marginal_weights(model, members), total)
    if method == "shapley": return shapley_shares(model, members)
    raise ValueError(f"unknown method {method}")

def repair_with_subsidies(alloc: list[int], members: list[Member]) -> tuple[list[int], list[dict]]:
    """If a member exceeds its cap (or its standalone baseline), move the excess to members with slack,
    proportionally to slack. Returns the new allocation and an explicit, inspectable subsidy record."""
    limit = [min(x for x in (m.baseline_cents, m.max_total_cents) if x is not None) for m in members]
    over = {i: alloc[i] - limit[i] for i in range(len(alloc)) if alloc[i] > limit[i]}
    if not over: return alloc, []
    excess = sum(over.values())
    slack = {i: limit[i] - alloc[i] for i in range(len(alloc)) if alloc[i] < limit[i]}
    if sum(slack.values()) < excess: return alloc, []   # infeasible: caller reports violations
    alloc = alloc[:]
    for i, e in over.items(): alloc[i] -= e
    shares = _round_to_total(_weights_to_shares([Fraction(v) for v in slack.values()], excess), excess)
    paid_by = {}
    for j, add in zip(slack, shares):
        alloc[j] += add; paid_by[members[j].id] = add
    return alloc, [dict(subsidised=[members[i].id for i in over], excess_cents=excess, paid_by=paid_by)]

def allocate(model: CostModel, members: list[Member], method: str, repair: bool = True) -> dict:
    total = model.cost(sum(m.qty for m in members))
    alloc = _round_to_total(_raw_shares(method, model, members, total), total)
    subsidies: list = []
    if repair: alloc, subsidies = repair_with_subsidies(alloc, members)
    baseline_total = sum(m.baseline_cents for m in members)
    rows, violations = [], []
    for m, a in zip(members, alloc):
        saving = m.baseline_cents - a
        if a > m.baseline_cents: violations.append(f"{m.id}: allocation exceeds standalone baseline")
        if m.max_total_cents is not None and a > m.max_total_cents: violations.append(f"{m.id}: allocation exceeds approved cap")
        rows.append(dict(member=m.id, qty=m.qty, baseline_cents=m.baseline_cents, contribution_cents=a,
                         saving_cents=saving, saving_pct=round(100 * saving / m.baseline_cents, 2) if m.baseline_cents else 0.0))
    pcts = [r["saving_pct"] for r in rows]
    result = dict(method=method, total_payable_cents=total, baseline_total_cents=baseline_total,
                  total_savings_cents=baseline_total - total, rows=rows, subsidies=subsidies, violations=violations,
                  feasible=not violations, fairness=dict(saving_pct_spread=round(max(pcts) - min(pcts), 2),
                  min_saving_pct=min(pcts), max_saving_pct=max(pcts)),
                  cost_breakdown=model.breakdown(sum(m.qty for m in members)))
    assert sum(r["contribution_cents"] for r in rows) == total, "budget balance broken"
    assert sum(r["saving_cents"] for r in rows) == result["total_savings_cents"], "savings mismatch"
    return result

def canonical_inputs(model: CostModel, members: list[Member], method: str) -> dict:
    return dict(model=asdict(model), members=[asdict(m) for m in members], method=method)

def input_hash(model, members, method) -> str:
    blob = json.dumps(canonical_inputs(model, members, method), sort_keys=True, separators=(",", ":"))
    return "0x" + hashlib.sha256(blob.encode()).hexdigest()

def explain(method: str) -> str:
    return {
     "proportional": "Total payable is split by quantity share. Simple and easy to audit, but ignores who actually creates the volume discount.",
     "marginal": "Each member's weight is how much the coalition's cost falls when they are in vs. out; weights are rescaled so contributions sum to the payable total.",
     "shapley": "Exact Shapley value of the cost-sharing game: each member pays their average marginal cost over all join orders. Satisfies efficiency and symmetry; cost grows factorially with members (fine for <=10)."}[method]

def compare_methods(model: CostModel, members: list[Member]) -> dict:
    return {m: allocate(model, members, m) for m in METHODS}

def verify_allocation(model: CostModel, members: list[Member], claimed: dict) -> dict:
    """Used by a participant to challenge an allocation: recompute from inputs and diff."""
    fresh = allocate(model, members, claimed["method"])
    diffs = [(a["member"], a["contribution_cents"], b["contribution_cents"])
             for a, b in zip(claimed["rows"], fresh["rows"]) if a["contribution_cents"] != b["contribution_cents"]]
    return dict(valid=not diffs and claimed["total_payable_cents"] == fresh["total_payable_cents"],
                discrepancies=[dict(member=m, claimed=c, recomputed=r) for m, c, r in diffs])
