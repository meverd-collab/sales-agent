"""Deterministic calculations. No LLM here, so results are reproducible and testable."""
from __future__ import annotations
import csv
import statistics
from pathlib import Path

from .models import CompetitorPrice, Deal, Lead, Product

# Lead score weights (sum = 1.0): BANT-style
W = {"budget": 0.25, "need": 0.25, "authority": 0.15, "timeline": 0.15, "engagement": 0.20}
HOT_MIN, WARM_MIN = 75.0, 50.0


def _read(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_leads(path) -> list[Lead]:
    return [Lead(r["lead_id"], r["company"], r["industry"], r["region"], int(r["employees"]),
                 float(r["budget"]), r["product_interest"], int(r["units"]), float(r["need_fit"]),
                 float(r["authority"]), int(r["timeline_days"]), float(r["engagement"]), r["source"])
            for r in _read(path)]


def load_products(path) -> dict[str, Product]:
    return {r["product"]: Product(r["product"], float(r["list_price"]), float(r["unit_cost"]),
                                  float(r["min_margin_pct"]), float(r["max_discount_pct"]),
                                  float(r["our_quality"])) for r in _read(path)}


def load_competitors(path) -> list[CompetitorPrice]:
    return [CompetitorPrice(r["product"], r["competitor"], float(r["price"]),
                            float(r["quality"]), r["date"]) for r in _read(path)]


def load_deals(path) -> list[Deal]:
    return [Deal(r["deal_id"], r["rep"], r["product"], r["customer"], float(r["amount"]),
                 r["status"], r["created"], r["closed"]) for r in _read(path)]


def load_targets(path) -> dict[str, float]:
    return {r["rep"]: float(r["monthly_target"]) for r in _read(path)}


# ---------- lead scoring ----------
def timeline_score(days: int) -> float:
    if days <= 30:
        return 1.0
    if days <= 60:
        return 0.7
    if days <= 120:
        return 0.4
    return 0.1


def budget_score(budget: float, units: int, list_price: float) -> float:
    need = units * list_price
    return min(1.0, budget / need) if need > 0 else 0.0


def score_lead(lead: Lead, product: Product | None) -> tuple[float, dict]:
    list_price = product.list_price if product else 0.0
    parts = {
        "budget": budget_score(lead.budget, lead.units, list_price),
        "need": lead.need_fit,
        "authority": lead.authority,
        "timeline": timeline_score(lead.timeline_days),
        "engagement": lead.engagement,
    }
    score = round(100 * sum(W[k] * v for k, v in parts.items()), 1)
    return score, {k: round(v, 2) for k, v in parts.items()}


def tier_of(score: float) -> str:
    return "HOT" if score >= HOT_MIN else "WARM" if score >= WARM_MIN else "COLD"


# ---------- competitor pricing ----------
def latest_per_competitor(rows: list[CompetitorPrice], product: str) -> list[CompetitorPrice]:
    latest: dict[str, CompetitorPrice] = {}
    for r in rows:
        if r.product == product and (r.competitor not in latest or r.date > latest[r.competitor].date):
            latest[r.competitor] = r
    return list(latest.values())


def value_parity_price(comps: list[CompetitorPrice], our_quality: float) -> float:
    """Average competitor price, adjusted for relative quality."""
    if not comps:
        return 0.0
    return statistics.mean(c.price * (our_quality / c.quality) for c in comps)


def floor_price(p: Product) -> float:
    return p.unit_cost / (1 - p.min_margin_pct / 100)


def target_price(p: Product, parity: float) -> float:
    if parity <= 0:
        return p.list_price
    return round(min(p.list_price, max(floor_price(p), parity)), 2)


# ---------- performance ----------
def grade(forecast_attainment: float) -> str:
    return "A" if forecast_attainment >= 1.0 else "B" if forecast_attainment >= 0.8 \
        else "C" if forecast_attainment >= 0.6 else "D"
