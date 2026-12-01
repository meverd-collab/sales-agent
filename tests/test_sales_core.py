import copy
import pytest

from src.sales_agent.core import analyze_sales, validate_input


def sample():
    return {
        "products": [{"product_id": "tape-50", "currency": "IRR", "unit": "roll",
                      "list_price": 100, "unit_cost": 60, "min_margin_pct": 20,
                      "max_discount_pct": 15, "our_quality": 0.9}],
        "leads": [{"lead_id": "L1", "company": "Shop A", "product_id": "tape-50",
                   "budget": 1000, "units": 5, "need_fit": 1, "authority": 1,
                   "timeline_days": 10, "engagement": 1}],
        "competitor_quotes": [{"product_id": "tape-50", "competitor": "C1",
                               "price": 90, "quality": 0.9, "currency": "IRR",
                               "unit": "roll", "observed_at": "2026-11-20"}],
        "deals": [{"rep": "R1", "amount": 500, "status": "won", "closed_at": "2026-11-10"}],
        "targets": [{"rep": "R1", "monthly_target": 1000}]
    }


def test_valid_input():
    assert validate_input(sample())


def test_missing_currency_rejected():
    d = sample()
    del d["products"][0]["currency"]
    with pytest.raises(ValueError, match="currency and unit"):
        validate_input(d)


def test_invalid_quality_rejected():
    d = sample()
    d["products"][0]["our_quality"] = 0
    with pytest.raises(ValueError):
        validate_input(d)


def test_non_comparable_currency_quote_ignored():
    d = sample()
    d["competitor_quotes"][0]["currency"] = "USD"
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["market_positions"][0]["comparable_competitors"] == 0
    assert r["market_positions"][0]["value_parity_price"] is None


def test_stale_quote_ignored():
    d = sample()
    d["competitor_quotes"][0]["observed_at"] = "2026-09-01"
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["market_positions"][0]["comparable_competitors"] == 0


def test_future_quote_ignored():
    d = sample()
    d["competitor_quotes"][0]["observed_at"] = "2026-12-01"
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["market_positions"][0]["comparable_competitors"] == 0


def test_lead_scoring_and_tier():
    r = analyze_sales(sample(), "2026-11", today="2026-11-30")
    assert r["lead_scores"][0]["tier"] == "HOT"
    assert r["lead_scores"][0]["score"] == 100


def test_unknown_product_lead_not_proposed():
    d = sample()
    d["leads"][0]["product_id"] = "missing"
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["lead_scores"][0]["tier"] == "UNSCORABLE"
    assert r["proposals"] == []


def test_proposal_respects_budget_units():
    d = sample()
    d["leads"][0]["budget"] = 150
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["proposals"][0]["units"] == 1
    assert r["proposals"][0]["total"] <= 150


def test_zero_budget_never_generates_unaffordable_unit():
    d = sample()
    d["leads"][0]["budget"] = 0
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["proposals"][0]["status"] == "budget_insufficient"


def test_price_floor_and_discount_limit():
    d = sample()
    d["products"][0]["unit_cost"] = 95
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["proposals"][0]["status"] == "not_viable"


def test_discount_requires_human_approval():
    d = sample()
    d["competitor_quotes"][0]["price"] = 70
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    proposal = r["proposals"][0]
    assert proposal["discount_pct"] > 10
    assert proposal["needs_human_approval"] is True


def test_forecast_not_invented_without_decided_deals():
    d = sample()
    d["deals"] = [{"rep": "R1", "amount": 500, "status": "open", "closed_at": "2026-11"}]
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["sales_performance"][0]["forecast"] is None
    assert r["sales_performance"][0]["forecast_status"] == "not_estimable"


def test_forecast_uses_month_decisions_and_open_pipeline():
    d = sample()
    d["deals"] = [
        {"rep": "R1", "amount": 400, "status": "won", "closed_at": "2026-11"},
        {"rep": "R1", "amount": 600, "status": "lost", "closed_at": "2026-11"},
        {"rep": "R1", "amount": 500, "status": "open", "closed_at": ""},
    ]
    r = analyze_sales(d, "2026-11", today="2026-11-30")
    assert r["sales_performance"][0]["forecast"] == 650


def test_all_outputs_are_advisory():
    r = analyze_sales(sample(), "2026-11", today="2026-11-30")
    assert r["safety"]["advisory_only"] is True
    assert r["safety"]["no_customer_contact_or_order_or_payment_is_performed"] is True


def test_open_deal_does_not_require_closed_date():
    d = sample()
    d["deals"] = [{"rep": "R1", "amount": 250, "status": "open", "closed_at": ""}]
    assert analyze_sales(d, "2026-11", today="2026-11-30")["sales_performance"][0]["forecast"] is None


def test_duplicate_product_id_rejected():
    d = sample()
    d["products"].append(copy.deepcopy(d["products"][0]))
    with pytest.raises(ValueError, match="Duplicate product_id"):
        validate_input(d)


def test_fractional_units_rejected():
    d = sample()
    d["leads"][0]["units"] = 1.5
    with pytest.raises(ValueError, match="whole number"):
        validate_input(d)


def test_invalid_competitor_date_rejected():
    d = sample()
    d["competitor_quotes"][0]["observed_at"] = "yesterday"
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        validate_input(d)


def test_invalid_report_month_rejected():
    with pytest.raises(ValueError, match="YYYY-MM"):
        analyze_sales(sample(), "November 2026", today="2026-11-30")


def test_open_deals_without_closed_month_are_not_counted_as_closed():
    d = sample()
    d["deals"] = [{"rep": "R1", "amount": 500, "status": "open", "closed_at": ""}]
    result = analyze_sales(d, "2026-11", today="2026-11-30")
    assert result["sales_performance"][0]["won_count"] == 0
    assert result["sales_performance"][0]["forecast_status"] == "not_estimable"


def test_zero_target_is_not_reported_as_above_target():
    d = sample()
    d["targets"][0]["monthly_target"] = 0
    result = analyze_sales(d, "2026-11", today="2026-11-30")
    assert result["sales_performance"][0]["forecast_status"] == "no_target"
    assert result["sales_performance"][0]["forecast_attainment"] is None


def test_malformed_iso_date_suffix_rejected():
    d = sample()
    d["competitor_quotes"][0]["observed_at"] = "2026-11-20-not-a-date"
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        validate_input(d)
