"""Optional LLM layer. Numbers come from code; Claude only writes the executive summary.
Without ANTHROPIC_API_KEY a template summary is used."""
from __future__ import annotations
import json
import os
from dataclasses import asdict

from .models import SalesReport

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")


def _fallback(r: SalesReport) -> str:
    hot = [s.lead.company for s in r.leads if s.tier == "HOT"]
    appr = [p.company for p in r.proposals if p.needs_approval]
    best = r.performance[0] if r.performance else None
    worst = r.performance[-1] if r.performance else None
    parts = [f"{len(hot)} hot lead(s): {', '.join(hot) or 'none'}."]
    if appr:
        parts.append(f"Proposals needing discount approval: {', '.join(appr)}.")
    if best and worst:
        parts.append(f"Top rep {best.rep} (forecast {best.forecast_attainment:.0%} of target); "
                     f"weakest {worst.rep} ({worst.forecast_attainment:.0%}).")
    return " ".join(parts)


def explain(r: SalesReport) -> str:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return _fallback(r)
    try:
        import anthropic
        data = asdict(r)
        data.pop("summary", None)
        msg = anthropic.Anthropic(api_key=key).messages.create(
            model=MODEL, max_tokens=500,
            system=("You are a sales operations analyst. Write a 4-6 sentence executive summary "
                    "in English for a sales director. Use ONLY the numbers provided. Highlight "
                    "hot leads, pricing risks vs competitors, discounts needing approval, and "
                    "reps at risk. Do not invent facts."),
            messages=[{"role": "user", "content": json.dumps(data, ensure_ascii=False)}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
    except Exception as exc:
        return _fallback(r) + f" (LLM unavailable: {type(exc).__name__})"
