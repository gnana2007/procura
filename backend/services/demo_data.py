"""SEEDED, FICTIONAL demo data. All suppliers and reputation evidence are SIMULATED."""
DEMO_BUSINESSES = {
 "greenpack": dict(name="GreenPack Supplies", wallet_env="WALLET_A", zone="north", category="packaging_boxes", qty=300, delivery_days=7, quality="standard",
    private=dict(baseline_unit_cents=500, own_delivery_cents=30000, max_unit_cents=480, budget_cents=185000, tax_bps=800), privacy=dict(share_baseline_for_allocation=True, share_negotiation_range=False)),
 "urbancart": dict(name="UrbanCart Retail", wallet_env="WALLET_B", zone="north", category="packaging_boxes", qty=250, delivery_days=7, quality="standard",
    private=dict(baseline_unit_cents=495, own_delivery_cents=28000, max_unit_cents=470, budget_cents=160000, tax_bps=800), privacy=dict(share_baseline_for_allocation=True, share_negotiation_range=False)),
 "freshbox": dict(name="FreshBox Distribution", wallet_env="WALLET_C", zone="north", category="packaging_boxes", qty=150, delivery_days=10, quality="standard",
    private=dict(baseline_unit_cents=520, own_delivery_cents=26000, max_unit_cents=500, budget_cents=110000, tax_bps=800), privacy=dict(share_baseline_for_allocation=True, share_negotiation_range=False)),
 "outsider":  dict(name="BlueLeaf Florists (non-matching)", wallet_env="WALLET_D", zone="south", category="flowers", qty=40, delivery_days=2, quality="premium",
    private=dict(baseline_unit_cents=900, own_delivery_cents=9000, max_unit_cents=800, budget_cents=40000, tax_bps=800), privacy=dict(share_baseline_for_allocation=False, share_negotiation_range=False)),
}
# supplier PRIVATE fields (floor_cents) are never sent to buyers
DEMO_SUPPLIERS = {
 "PackRight Ltd":  dict(tiers=((1, 520), (200, 480), (500, 445), (800, 420)), floor=410, delivery_base=24000, delivery_per_unit=4, lead_days=5, quality="premium",  concede=0.35, evidence=dict(completed=42, disputed=2, ontime=39)),
 "BoxWorks Co":    dict(tiers=((1, 500), (200, 470), (500, 440), (800, 425)), floor=425, delivery_base=18000, delivery_per_unit=6, lead_days=7, quality="standard", concede=0.30, evidence=dict(completed=25, disputed=1, ontime=23)),
 "QuickCarton":    dict(tiers=((1, 470), (200, 440), (500, 415), (800, 400)), floor=395, delivery_base=20000, delivery_per_unit=5, lead_days=6, quality="basic",    concede=0.25, evidence=dict(completed=12, disputed=4, ontime=8)),
}
QUALITY_RANK = {"basic": 0, "standard": 1, "premium": 2}
