import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from sales_agent import agents, explain, report, tools  # noqa: E402


def main() -> None:
    d = Path(os.getenv("DATA_DIR", "data"))
    rep = agents.supervisor(
        tools.load_leads(d / "leads.csv"), tools.load_products(d / "products.csv"),
        tools.load_competitors(d / "competitors.csv"), tools.load_deals(d / "sales.csv"),
        tools.load_targets(d / "targets.csv"), os.getenv("REPORT_MONTH") or None)
    rep.summary = explain.explain(rep)
    out = Path("output")
    out.mkdir(exist_ok=True)
    md = report.to_markdown(rep)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "report.json").write_text(json.dumps(asdict(rep), indent=2, ensure_ascii=False), encoding="utf-8")
    print(md)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(md)


if __name__ == "__main__":
    main()
