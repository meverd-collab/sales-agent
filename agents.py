"""Four agents + a supervisor.
Prospecting -> Competitor pricing -> Proposal -> Performance."""
from __future__ import annotations
import math

from . import tools
from .models import (CompetitorPrice, Deal, Lead, MarketPosition, Product, Proposal,
                     RepPerformance, SalesReport, ScoredLead)

APPROVAL_DISCOUNT_PCT = 10.0


# 1) Prospecting Agent: who is worth our time?
def prospecting_agent(leads: list[Lead], products: dict[str, Product]) -> list[ScoredLead]:
    out = []
    for l in leads:
        score, parts = tools.score_lead(l, products.get(l.product_interest))
        tier = tools.tier_of(score)
        action = {"HOT": "Call within 24h and send a proposal",
                  "WARM": "Send tailored case study, book a demo",
                  "COLD": "Add to nurture sequence, review in 30 days"}[tier]
        out.append(ScoredLead(l, score, tier, parts, action))
    return sorted(out, key=lambda s: -s.score)


# 2) Competitor Pricing Agent: where do we stand?
def competitor_agent(products: dict[str, Product], rows: list[CompetitorPrice]) -> list[MarketPosition]:
    out = []
    for p in products.values():
        comps = tools.latest_per_competitor(rows, p.product)
        if not comps:
            out.append(MarketPosition(p.product, p.list_price, 0, 0, 0, 0, 0, "at_market",
                                      "No competitor data."))
            continue
        prices = [c.price for c in comps]
        parity = tools.value_parity_price(comps, p.our_quality)
        ratio = p.list_price / parity
        pos = "above_market" if ratio > 1.05 else "below_market" if ratio < 0.95 else "at_market"
        advice = {
            "above_market": f"List is {100*(ratio-1):.0f}% above value-parity price; "
                            "allow a controlled discount or stress quality/service.",
            "at_market": "List is in line with value-parity price; hold price.",
            "below_market": f"List is {100*(1-ratio):.0f}% below value-parity price; "
                            "room to raise price or discount less.",
        }[pos]
        out.append(MarketPosition(p.product, p.list_price, len(comps), min(prices),
                                  round(sum(prices) / len(prices), 2), max(prices),
                                  round(parity, 2), pos, advice))
    return out


# 3) Proposal Agent: what do we offer?
def proposal_agent(scored: ScoredLead, products: dict[str, Product],
                   market: dict[str, MarketPosition]) -> Proposal | None:
    if scored.tier == "COLD":
        return None
    l = scored.lead
    p = products.get(l.product_interest)
    if p is None:
        return None
    floor = tools.floor_price(p)
    parity = market[p.product].value_parity_price if p.product in market else 0.0
    target = tools.target_price(p, parity)
    # HOT leads get the full market-based price; WARM leads get half the concession
    price = target if scored.tier == "HOT" else round((p.list_price + target) / 2, 2)
    price = max(price, round(floor, 2))
    discount = round(100 * (p.list_price - price) / p.list_price, 1)
    margin = round(100 * (price - p.unit_cost) / price, 1)
    affordable = math.floor(l.budget / price) if price > 0 else 0
    notes = []
    units = l.units
    if affordable < l.units:
        notes.append(f"Budget {l.budget:,.0f} covers {affordable} of {l.units} units; "
                     "propose phased rollout.")
        units = max(affordable, 1)
    if discount > p.max_discount_pct:
        notes.append(f"Discount {discount}% exceeds product limit {p.max_discount_pct}%.")
    if l.authority < 0.5:
        notes.append("Contact has low decision authority; identify and engage the economic buyer.")
    notes.append(f"Walk-away floor price {floor:,.2f} (min margin {p.min_margin_pct}%).")
    return Proposal(l.lead_id, l.company, p.product, units, p.list_price, price, round(floor, 2),
                    discount, margin, round(units * price, 2), affordable,
                    discount > APPROVAL_DISCOUNT_PCT or discount > p.max_discount_pct, notes)


# 4) Performance Agent: how is the team doing?
def performance_agent(deals: list[Deal], targets: dict[str, float], month: str) -> list[RepPerformance]:
    out = []
    for rep, target in targets.items():
        mine = [d for d in deals if d.rep == rep]
        won = [d for d in mine if d.status == "won" and d.closed.startswith(month)]
        lost = [d for d in mine if d.status == "lost" and d.closed.startswith(month)]
        open_ = [d for d in mine if d.status == "open"]
        decided = len(won) + len(lost)
        win_rate = len(won) / decided if decided else 0.0
        won_amt = sum(d.amount for d in won)
        open_val = sum(d.amount for d in open_)
        forecast = won_amt + open_val * win_rate
        att = won_amt / target if target else 0.0
        fatt = forecast / target if target else 0.0
        alerts = []
        if win_rate < 0.4 and decided >= 2:
            alerts.append(f"Low win rate ({win_rate:.0%})")
        if fatt < 0.8:
            alerts.append("Forecast below 80% of target")
        if open_val < target * 0.5:
            alerts.append("Thin pipeline (open < 50% of target)")
        out.append(RepPerformance(rep, won_amt, len(won), len(lost), round(win_rate, 2), open_val,
                                  round(forecast, 2), target, round(att, 2), round(fatt, 2),
                                  tools.grade(fatt), alerts))
    return sorted(out, key=lambda r: -r.forecast_attainment)


def latest_month(deals: list[Deal]) -> str:
    closed = [d.closed for d in deals if d.closed]
    return max(closed)[:7] if closed else ""


def supervisor(leads, products, competitors, deals, targets, month: str | None = None) -> SalesReport:
    scored = prospecting_agent(leads, products)
    market = competitor_agent(products, competitors)
    market_by = {m.product: m for m in market}
    proposals = [pr for s in scored if (pr := proposal_agent(s, products, market_by))]
    month = month or latest_month(deals)
    perf = performance_agent(deals, targets, month)
    return SalesReport(month, scored, proposals, market, perf)
