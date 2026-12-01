"""Legacy v1 tests retained for reference; v2 has its own offline test suite."""
import pytest
pytest.skip("Legacy v1 tests target the removed src/sales_agent agents/tools package.", allow_module_level=True)

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from sales_agent import agents, tools  # noqa: E402

D = Path(__file__).parent.parent / "data"


def _load():
    return (tools.load_leads(D / "leads.csv"), tools.load_products(D / "products.csv"),
            tools.load_competitors(D / "competitors.csv"), tools.load_deals(D / "sales.csv"),
            tools.load_targets(D / "targets.csv"))


def test_weights_sum_to_one():
    assert abs(sum(tools.W.values()) - 1.0) < 1e-9


def test_tiers():
    assert tools.tier_of(80) == "HOT" and tools.tier_of(60) == "WARM" and tools.tier_of(10) == "COLD"


def test_hot_lead_ranked_first_and_cold_has_no_proposal():
    leads, prods, comps, deals, targets = _load()
    r = agents.supervisor(leads, prods, comps, deals, targets)
    assert r.leads[0].tier == "HOT"
    cold = {s.lead.company for s in r.leads if s.tier == "COLD"}
    assert cold and not cold & {p.company for p in r.proposals}


def test_offer_never_below_floor_margin():
    leads, prods, comps, deals, targets = _load()
    r = agents.supervisor(leads, prods, comps, deals, targets)
    for p in r.proposals:
        assert p.offer_price >= p.floor_price - 0.01


def test_latest_competitor_price_used():
    _, _, comps, _, _ = _load()
    rival = [c for c in tools.latest_per_competitor(comps, "crm_suite") if c.competitor == "RivalSoft"][0]
    assert rival.price == 1050  # newer record wins


def test_budget_limits_units():
    leads, prods, comps, deals, targets = _load()
    r = agents.supervisor(leads, prods, comps, deals, targets)
    bright = [p for p in r.proposals if p.company == "Bright Retail"][0]
    assert bright.units == bright.units_affordable < 8


def test_performance_grades():
    leads, prods, comps, deals, targets = _load()
    r = agents.supervisor(leads, prods, comps, deals, targets, "2026-11")
    by = {x.rep: x for x in r.performance}
    assert by["Omid"].grade == "C" and by["Omid"].alerts
    assert by["Lena"].grade == "A"
