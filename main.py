"""Sales Agent v2 entry point. Offline and deterministic; no LLM calls."""
import argparse, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from sales_agent import analyze_sales  # noqa: E402

def main():
    parser = argparse.ArgumentParser(description="Deterministic Sales Agent")
    parser.add_argument("--input", default=os.getenv("SALES_INPUT_FILE", os.getenv("INPUT_PATH", "data/sales_input.json")))
    parser.add_argument("--month", default=os.getenv("REPORT_MONTH") or None)
    args = parser.parse_args()
    input_path = Path(args.input)
    output = Path(os.getenv("SALES_OUTPUT_DIR", "output"))
    output.mkdir(parents=True, exist_ok=True)
    if not input_path.is_file():
        result = {"status": "insufficient_data", "reason": f"Structured sales input not found: {input_path.as_posix()}", "required_input_contract": "SALES_INPUT_SCHEMA.md", "no_demo_data_used": True, "safety": {"advisory_only": True, "no_customer_contact_or_order_or_payment_is_performed": True}}
    else:
        data = json.loads(input_path.read_text(encoding="utf-8"))
        result = analyze_sales(data, report_month=args.month)
    (output / "sales_report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# گزارش مدیر فروش", "", f"**وضعیت:** {result.get('status', 'unknown')}", ""]
    if result["status"] == "insufficient_data":
        lines += [result["reason"], "", "قالب داده موردنیاز: SALES_INPUT_SCHEMA.md"]
    else:
        lines += [f"**ماه گزارش:** {result['report_month']}", "", f"- تعداد سرنخ‌ها: {len(result['lead_scores'])}", f"- تعداد پیشنهادها: {len(result['proposals'])}", f"- تعداد محصولات بررسی‌شده: {len(result['market_positions'])}", "", "## سرنخ‌ها", "", "| شناسه | امتیاز | گروه | اقدام بعدی |", "|---|---:|---|---|"]
        for item in result["lead_scores"]:
            lines.append(f"| {item.get('lead_id', '')} | {item.get('score', '-')} | {item['tier']} | {item.get('next_action', item.get('reason', ''))} |")
        lines += ["", "## پیشنهادهای فروش", "", "| سرنخ | وضعیت | تعداد | قیمت پیشنهادی | تخفیف | تأیید انسانی |", "|---|---|---:|---:|---:|---|"]
        for p in result["proposals"]:
            lines.append(f"| {p.get('lead_id', '')} | {p['status']} | {p.get('units', '-')} | {p.get('offer_price', '-')} | {p.get('discount_pct', '-')}% | {p.get('needs_human_approval', '-')} |")
        lines += ["", "## پایش عملکرد", "", "| کارشناس | فروش قطعی | نرخ برد | پیش‌بینی | هدف | وضعیت |", "|---|---:|---:|---:|---:|---|"]
        for p in result["sales_performance"]:
            lines.append(f"| {p['rep']} | {p['won_amount']} | {p['win_rate']} | {p['forecast']} | {p['target']} | {p['forecast_status']} |")
        lines += ["", "## محدودیت و کنترل", "", "- خروجی صرفاً پیشنهاد تحلیلی است.", "- هیچ تماس، ارسال پیشنهاد، سفارش، پرداخت یا قراردادی انجام نشده است.", "- پیش‌بینی فروش ساده است و بر اساس مرحله و سن معامله تعدیل نمی‌شود."]
    md = "\n".join(lines) + "\n"
    (output / "sales_report.md").write_text(md, encoding="utf-8")
    print(md)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f: f.write(md)

if __name__ == "__main__":
    main()