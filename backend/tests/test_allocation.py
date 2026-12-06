import itertools
from backend.allocation.engine import *

TIERS = ((1, 500), (200, 460), (500, 420), (800, 400))
M = CostModel(TIERS, delivery_base_cents=30000, delivery_per_unit_cents=5, tax_bps=800)
def members():
    return [Member("A", 300, 300*500+30000+1500 + 14000, 200000),
            Member("B", 250, 250*495+28000+1250 + 12000, None),
            Member("C", 150, 150*520+26000+750 + 9000, None)]

def test_budget_balance_and_savings_all_methods():
    for meth in METHODS:
        r = allocate(M, members(), meth)
        assert sum(x["contribution_cents"] for x in r["rows"]) == r["total_payable_cents"]
        assert sum(x["saving_cents"] for x in r["rows"]) == r["total_savings_cents"]

def test_shapley_efficiency_and_symmetry():
    ms = [Member("X", 100, 10**6), Member("Y", 100, 10**6), Member("Z", 300, 10**6)]
    sh = shapley_shares(M, ms)
    assert sum(sh) == M.cost(500)
    assert sh[0] == sh[1]

def test_exact_shapley_matches_bruteforce_permutations():
    ms = members(); n = len(ms); acc = [Fraction(0)]*n
    perms = list(itertools.permutations(range(n)))
    for p in perms:
        seen = ()
        for i in p:
            acc[i] += M.cost(sum(ms[j].qty for j in seen+(i,))) - M.cost(sum(ms[j].qty for j in seen)); seen += (i,)
    assert [a/len(perms) for a in acc] == shapley_shares(M, ms)

def test_reproducible_and_verifiable():
    r = allocate(M, members(), "shapley")
    assert input_hash(M, members(), "shapley") == input_hash(M, members(), "shapley")
    assert verify_allocation(M, members(), r)["valid"]
    r["rows"][0]["contribution_cents"] += 1
    assert not verify_allocation(M, members(), r)["valid"]

def test_cap_violation_repaired_with_visible_subsidy():
    ms = members(); ms[0] = Member("A", 300, ms[0].baseline_cents, 100000)  # tight cap
    raw = allocate(M, ms, "proportional", repair=False)
    assert not raw["feasible"]
    fixed = allocate(M, ms, "proportional")
    assert fixed["feasible"] and fixed["subsidies"] and fixed["rows"][0]["contribution_cents"] <= 100000

def test_infeasible_reported_not_hidden():
    ms = [Member("A", 10, 1, 1), Member("B", 10, 1, 1)]
    assert not allocate(M, ms, "shapley")["feasible"]
