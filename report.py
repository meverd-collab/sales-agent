from __future__ import annotations
from .models import SalesReport

TIER = {"HOT": "🔥 HOT", "WARM": "🟡 WARM", "COLD": "🔵 COLD"}


def to_markdown(r: SalesReport) -> str:
    L = [f"# Sales Report ({r.month})", "", "## Summary", "", r.summary, "",
         "## 1. Leads", "",
         "| Company | Score | Tier | Product | Next action |", "|---|---|---|---|---|"]
    for s in r.leads:
        L.append(f"| {s.lead.company} | {s.score} | {TIER[s.tier]} | {s.lead.product_interest} | {s.next_action} |")
    L += ["", "## 2. Proposals", "",
          "| Company | Product | Units | List | Offer | Discount | Margin | Total | Approval |",
          "|---|---|---|---|---|---|---|---|---|"]
    for p in r.proposals:
        L.append(f"| {p.company} | {p.product} | {p.units} | {p.list_price:,.0f} | {p.offer_price:,.0f} | "
                 f"{p.discount_pct}% | {p.margin_pct}% | {p.total:,.0f} | {'YES' if p.needs_approval else 'no'} |")
    for p in r.proposals:
        if p.notes:
            L += ["", f"**{p.company}:** " + " ".join(p.notes)]
    L += ["", "## 3. Competitor pricing", "",
          "| Product | Our list | Min | Avg | Max | Value-parity | Position | Advice |",
          "|---|---|---|---|---|---|---|---|"]
    for m in r.market:
        L.append(f"| {m.product} | {m.our_list:,.0f} | {m.min_price:,.0f} | {m.avg_price:,.0f} | "
                 f"{m.max_price:,.0f} | {m.value_parity_price:,.0f} | {m.position} | {m.advice} |")
    L += ["", "## 4. Sales performance", "",
          "| Rep | Won | Win rate | Open | Forecast | Target | Attainment | Forecast % | Grade | Alerts |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for x in r.performance:
        L.append(f"| {x.rep} | {x.won_amount:,.0f} | {x.win_rate:.0%} | {x.open_value:,.0f} | "
                 f"{x.forecast:,.0f} | {x.target:,.0f} | {x.attainment:.0%} | {x.forecast_attainment:.0%} | "
                 f"{x.grade} | {'; '.join(x.alerts) or '-'} |")
    return "\n".join(L) + "\n"
