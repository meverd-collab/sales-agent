import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sales_agent import analyze_sales, validate_input

DEMO = json.loads((ROOT / "data" / "demo_sales_input.json").read_text(encoding="utf-8"))


def test_demo_input_contract_and_full_analysis():
    assert validate_input(DEMO) is True
    result = analyze_sales(DEMO, report_month="2026-11", today="2026-12-01")
    assert result["status"] == "completed"
    assert len(result["lead_scores"]) == 3
    assert len(result["market_positions"]) == 1
    assert result["safety"]["advisory_only"] is True


def test_competitor_quotes_filter_stale_future_and_currency_mismatch():
    result = analyze_sales(DEMO, report_month="2026-11", today="2026-12-01")
    market = result["market_positions"][0]
    assert market["comparable_competitors"] == 2
    assert market["min_price"] == 800000
    assert market["max_price"] == 820000


def test_offer_respects_margin_floor_and_flags_discount_for_approval():
    result = analyze_sales(DEMO, report_month="2026-11", today="2026-12-01")
    hot = next(x for x in result["proposals"] if x["lead_id"] == "DEMO-LEAD-HOT")
    assert hot["status"] == "advisory_only"
    assert hot["offer_price"] >= hot["floor_price"]
    assert hot["gross_margin_pct"] >= 20
    assert hot["discount_pct"] > 10
    assert hot["needs_human_approval"] is True
    assert hot["units"] <= 1


def test_sales_rep_forecast_and_insufficient_history():
    result = analyze_sales(DEMO, report_month="2026-11", today="2026-12-01")
    ali = next(x for x in result["sales_performance"] if x["rep"] == "DEMO-Ali")
    sara = next(x for x in result["sales_performance"] if x["rep"] == "DEMO-Sara")
    assert ali["win_rate"] == 0.5
    assert ali["forecast"] == 2500000
    assert sara["forecast"] is None
    assert sara["forecast_status"] == "not_estimable"


def test_duplicate_product_id_is_rejected():
    invalid = json.loads(json.dumps(DEMO))
    invalid["products"].append(dict(invalid["products"][0]))
    try:
        validate_input(invalid)
    except ValueError as exc:
        assert "Duplicate product_id" in str(exc)
    else:
        raise AssertionError("Duplicate product_id should be rejected")

# Regression suite uses only explicitly synthetic demo records.
