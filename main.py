"""CLI for deterministic sales analysis from an explicit JSON input."""
import argparse, json
from pathlib import Path
from src.sales_agent import analyze_sales


def render_markdown(r):
    lines=[f"# Sales report — {r['report_month']}","","## Lead qualification","","| Lead | Company | Score | Tier |","|---|---|---:|---|"]
    for x in r["lead_scores"]:
        lines.append(f"| {x['lead_id']} | {x.get('company','')} | {x.get('score') if x.get('score') is not None else '—'} | {x['tier']} |")
    lines += ["","## Market position","","| Product | Comparable competitors | Value-parity price | Position |","|---|---:|---:|---|"]
    for x in r["market_positions"]:
        lines.append(f"| {x['product_id']} | {x['comparable_competitors']} | {x['value_parity_price'] if x['value_parity_price'] is not None else '—'} | {x['position']} |")
    lines += ["","## Proposals","","| Lead | Status | Units | Offer price | Discount | Approval |","|---|---|---:|---:|---:|---|"]
    for x in r["proposals"]:
        lines.append(f"| {x['lead_id']} | {x['status']} | {x.get('units','—')} | {x.get('offer_price','—')} | {x.get('discount_pct','—')}% | {x.get('needs_human_approval','—')} |")
    lines += ["","## Sales performance","","| Rep | Won | Win rate | Open pipeline | Forecast | Target | Status |","|---|---:|---:|---:|---:|---:|---|"]
    for x in r["sales_performance"]:
        lines.append(f"| {x['rep']} | {x['won_amount']} | {x['win_rate'] if x['win_rate'] is not None else '—'} | {x['open_pipeline']} | {x['forecast'] if x['forecast'] is not None else '—'} | {x['target']} | {x['forecast_status']} |")
    lines += ["","## Safety","","- Advisory analysis only.","- No customer contact, offer dispatch, order, payment, or contract is performed.","- Human approval is required for discounts above 10%.",""]
    return "\n".join(lines)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--input",default="data/sales_input.json")
    p.add_argument("--month",default=None)
    p.add_argument("--today",default=None)
    p.add_argument("--output-dir",default="output")
    a=p.parse_args()
    src=Path(a.input)
    if not src.is_file():
        raise SystemExit(f"Input file not found: {src}. Supply a real sales JSON input; no demo data is generated.")
    data=json.loads(src.read_text(encoding="utf-8"))
    result=analyze_sales(data,report_month=a.month,today=a.today)
    out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    (out/"sales_report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    md=render_markdown(result)
    (out/"sales_report.md").write_text(md,encoding="utf-8")
    print(md)


if __name__=="__main__":
    main()
