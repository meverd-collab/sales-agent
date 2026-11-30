"""Deterministic, auditable sales analysis.

Input is a JSON object with products, leads, competitor_quotes, deals and targets.
All monetary values must use the same explicit currency and product unit for each
product. No external API, scraping, purchase or customer contact is performed.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import mean

WEIGHTS = {"budget": .25, "need_fit": .25, "authority": .15, "timeline": .15, "engagement": .20}
GLOBAL_APPROVAL_DISCOUNT_PCT = 10.0


def _number(value, name, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    value = float(value)
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ValueError(f"{name} must be <= {maximum}")
    return value


def validate_input(data):
    if not isinstance(data, dict):
        raise ValueError("Input must be a JSON object")
    for key in ("products", "leads", "competitor_quotes", "deals", "targets"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"{key} must be a list")
    if not data["products"]:
        raise ValueError("No product records supplied")
    product_ids = set()
    for p in data["products"]:
        pid = str(p.get("product_id", "")).strip()
        if not pid or pid in product_ids:
            raise ValueError("product_id must be present and unique")
        product_ids.add(pid)
        if not p.get("currency") or not p.get("unit"):
            raise ValueError(f"{pid}: currency and unit are required")
        list_price = _number(p.get("list_price"), f"{pid}.list_price", 0.000001)
        cost = _number(p.get("unit_cost"), f"{pid}.unit_cost", 0)
        margin = _number(p.get("min_margin_pct"), f"{pid}.min_margin_pct", 0, 99.99)
        _number(p.get("max_discount_pct"), f"{pid}.max_discount_pct", 0, 100)
        _number(p.get("our_quality", 1), f"{pid}.our_quality", .01, 1)
        if cost >= list_price:
            # Allowed as an input condition, but the product will be marked unviable.
            pass
        if margin >= 100:
            raise ValueError(f"{pid}.min_margin_pct must be below 100")
    for l in data["leads"]:
        _number(l.get("budget"), "lead.budget", 0)
        _number(l.get("units"), "lead.units", 1)
        for field in ("need_fit", "authority", "engagement"):
            _number(l.get(field), f"lead.{field}", 0, 1)
        _number(l.get("timeline_days"), "lead.timeline_days", 0)
    for q in data["competitor_quotes"]:
        _number(q.get("price"), "competitor.price", .000001)
        _number(q.get("quality"), "competitor.quality", .01, 1)
        if not q.get("product_id") or not q.get("currency") or not q.get("unit") or not q.get("observed_at"):
            raise ValueError("Competitor quote requires product_id, currency, unit and observed_at")
    for d in data["deals"]:
        _number(d.get("amount"), "deal.amount", 0)
        if d.get("status") not in ("won", "lost", "open"):
            raise ValueError("deal.status must be won, lost or open")
        if not d.get("rep") or not d.get("closed_at"):
            raise ValueError("deal requires rep and closed_at (YYYY-MM or YYYY-MM-DD)")
    for t in data["targets"]:
        _number(t.get("monthly_target"), "target.monthly_target", 0)
        if not t.get("rep"):
            raise ValueError("target.rep is required")
    return True


def _timeline_score(days):
    if days <= 30: return 1.0
    if days <= 60: return .7
    if days <= 120: return .4
    return .1


def _latest_comparable_quotes(product, quotes, today, max_age_days):
    latest = {}
    for q in quotes:
        if q["product_id"] != product["product_id"]:
            continue
        if q["currency"] != product["currency"] or q["unit"] != product["unit"]:
            continue
        observed = date.fromisoformat(q["observed_at"][:10])
        age = (today - observed).days
        if age < 0 or age > max_age_days:
            continue
        key = q["competitor"]
        if key not in latest or q["observed_at"] > latest[key]["observed_at"]:
            latest[key] = q
    return list(latest.values())


def analyze_sales(data, report_month=None, today=None, max_quote_age_days=30):
    validate_input(data)
    today = date.fromisoformat(today) if isinstance(today, str) else (today or date.today())
    month = report_month or max((d["closed_at"][:7] for d in data["deals"]), default=today.strftime("%Y-%m"))
    products = {p["product_id"]: p for p in data["products"]}
    market = {}
    for pid, p in products.items():
        quotes = _latest_comparable_quotes(p, data["competitor_quotes"], today, max_quote_age_days)
        if not quotes:
            market[pid] = {"product_id": pid, "comparable_competitors": 0,
                           "value_parity_price": None, "position": "unknown",
                           "note": "No recent comparable competitor quotes; no market price inferred."}
            continue
        parity = mean(q["price"] * (p.get("our_quality", 1) / q["quality"]) for q in quotes)
        ratio = p["list_price"] / parity
        position = "above_market" if ratio > 1.05 else "below_market" if ratio < .95 else "at_market"
        market[pid] = {"product_id": pid, "comparable_competitors": len(quotes),
                       "min_price": min(q["price"] for q in quotes),
                       "average_price": round(mean(q["price"] for q in quotes), 2),
                       "max_price": max(q["price"] for q in quotes),
                       "value_parity_price": round(parity, 2), "position": position}
    scored = []
    for lead in data["leads"]:
        p = products.get(lead["product_id"])
        if p is None:
            scored.append({"lead_id": lead.get("lead_id"), "score": None, "tier": "UNSCORABLE",
                           "reason": "Unknown product_id; lead excluded from proposal."})
            continue
        budget_ratio = min(1.0, lead["budget"] / (lead["units"] * p["list_price"]))
        parts = {"budget": budget_ratio, "need_fit": lead["need_fit"],
                 "authority": lead["authority"], "timeline": _timeline_score(lead["timeline_days"]),
                 "engagement": lead["engagement"]}
        score = round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()), 1)
        tier = "HOT" if score >= 75 else "WARM" if score >= 50 else "COLD"
        scored.append({"lead_id": lead["lead_id"], "company": lead.get("company", ""),
                       "product_id": lead["product_id"], "score": score, "tier": tier,
                       "breakdown": {k: round(v, 3) for k, v in parts.items()},
                       "next_action": {"HOT": "Prioritize personal contact and qualify buying process",
                                       "WARM": "Send relevant information and schedule follow-up",
                                       "COLD": "Low-cost nurture; do not spend high-touch sales time"}[tier]})
    proposals = []
    for item in scored:
        if item["tier"] not in ("HOT", "WARM"):
            continue
        lead = next(x for x in data["leads"] if x["lead_id"] == item["lead_id"])
        p = products[lead["product_id"]]
        floor_margin = p["unit_cost"] / (1 - p["min_margin_pct"] / 100)
        max_discount_floor = p["list_price"] * (1 - p["max_discount_pct"] / 100)
        floor = max(floor_margin, max_discount_floor)
        if floor > p["list_price"]:
            proposals.append({"lead_id": lead["lead_id"], "status": "not_viable",
                              "reason": "Required margin/cost floor exceeds list price; no offer generated."})
            continue
        parity = market[p["product_id"]]["value_parity_price"]
        target = min(p["list_price"], max(floor, parity if parity is not None else p["list_price"]))
        offer = target if item["tier"] == "HOT" else (p["list_price"] + target) / 2
        affordable = int(lead["budget"] // offer) if offer > 0 else 0
        units = min(int(lead["units"]), affordable)
        if units < 1:
            proposals.append({"lead_id": lead["lead_id"], "status": "budget_insufficient",
                              "reason": "Budget does not cover even one unit at the permitted offer price."})
            continue
        discount = round(100 * (p["list_price"] - offer) / p["list_price"], 2)
        margin = round(100 * (offer - p["unit_cost"]) / offer, 2)
        proposals.append({"lead_id": lead["lead_id"], "status": "advisory_only",
                          "product_id": p["product_id"], "currency": p["currency"], "unit": p["unit"],
                          "units": units, "list_price": p["list_price"], "offer_price": round(offer, 2),
                          "floor_price": round(floor, 2), "discount_pct": discount,
                          "gross_margin_pct": margin, "total": round(units * offer, 2),
                          "needs_human_approval": discount > GLOBAL_APPROVAL_DISCOUNT_PCT,
                          "approval_reason": "Discount exceeds 10% policy threshold" if discount > GLOBAL_APPROVAL_DISCOUNT_PCT else None})
    performance = []
    for target in data["targets"]:
        rep = target["rep"]
        mine = [d for d in data["deals"] if d["rep"] == rep]
        won = [d for d in mine if d["status"] == "won" and d["closed_at"].startswith(month)]
        lost = [d for d in mine if d["status"] == "lost" and d["closed_at"].startswith(month)]
        open_deals = [d for d in mine if d["status"] == "open"]
        decided = len(won) + len(lost)
        win_rate = len(won) / decided if decided else None
        won_amount = sum(d["amount"] for d in won)
        open_amount = sum(d["amount"] for d in open_deals)
        forecast = won_amount + open_amount * win_rate if win_rate is not None else None
        target_amount = target["monthly_target"]
        performance.append({"rep": rep, "won_amount": round(won_amount, 2), "won_count": len(won),
                            "lost_count": len(lost), "win_rate": round(win_rate, 3) if win_rate is not None else None,
                            "open_pipeline": round(open_amount, 2),
                            "forecast": round(forecast, 2) if forecast is not None else None,
                            "target": target_amount,
                            "target_attainment": round(won_amount / target_amount, 3) if target_amount else None,
                            "forecast_attainment": round(forecast / target_amount, 3) if forecast is not None and target_amount else None,
                            "forecast_status": "not_estimable" if forecast is None else
                                ("above_target" if forecast >= target_amount else "below_target"),
                            "caveat": "Forecast omitted until at least one won/lost deal exists in the selected month." if forecast is None else
                                "Simple historical win-rate forecast; not stage- or age-adjusted."})
    return {"status": "completed", "report_month": month, "currency_note": "Compare monetary values only within matching currency and product unit.",
            "lead_scores": scored, "market_positions": list(market.values()),
            "proposals": proposals, "sales_performance": performance,
            "safety": {"advisory_only": True, "human_approval_required_for_discount_over_10_percent": True,
                       "no_customer_contact_or_order_or_payment_is_performed": True}}
