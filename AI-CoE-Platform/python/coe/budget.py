"""Chargeback and token-budget reporting from usage rows."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta


def alert_level(pct: float, thresholds: list[float]) -> str:
    t50, t80, t100 = thresholds
    if pct >= t100:
        return "BREACH"
    if pct >= t80:
        return "WARNING"
    if pct >= t50:
        return "WATCH"
    return "OK"


def build_report(cfg: dict, projects: list[dict], rows: list[dict],
                 window_days: int = 30) -> dict:
    """projects must already be enriched (need budget_cost)."""
    if not rows:
        end_d = date.today()
    else:
        end_d = max(date.fromisoformat(r["date"]) for r in rows)
    start_d = end_d - timedelta(days=window_days)
    run_start = end_d - timedelta(days=7)

    agg = defaultdict(lambda: {"cost": 0.0, "requests": 0, "tokens": 0})
    last7 = defaultdict(float)
    daily = defaultdict(float)
    models = defaultdict(float)
    for r in rows:
        d = date.fromisoformat(r["date"])
        if d > start_d:
            a = agg[r["project_id"]]
            a["cost"] += r["cost"]
            a["requests"] += r["requests"]
            a["tokens"] += r["input_tokens"] + r["output_tokens"]
            daily[r["date"]] += r["cost"]
            models[r["model"]] += r["cost"]
        if d > run_start:
            last7[r["project_id"]] += r["cost"]

    entries = []
    for p in projects:
        a = agg.get(p["id"], {"cost": 0.0, "requests": 0, "tokens": 0})
        budget = p["budget_cost"]
        pct = a["cost"] / budget if budget else 0.0
        level = "NO USAGE" if a["cost"] == 0 else alert_level(pct, cfg["alert_thresholds"])
        entries.append({
            "project_id": p["id"], "project": p["name"], "team": p["team"],
            "model": p["model"], "status": p["status"],
            "budget_cost": budget, "spend": round(a["cost"], 2), "pct": round(pct, 4),
            "level": level, "requests": a["requests"], "tokens": a["tokens"],
            "run_rate_month": round(last7.get(p["id"], 0.0) / 7 * 30, 2),
        })

    teams = defaultdict(lambda: {"budget_cost": 0.0, "spend": 0.0})
    for e in entries:
        teams[e["team"]]["budget_cost"] += e["budget_cost"]
        teams[e["team"]]["spend"] += e["spend"]
    team_rows = [
        {"team": t, "budget_cost": v["budget_cost"], "spend": round(v["spend"], 2),
         "variance": round(v["budget_cost"] - v["spend"], 2),
         "pct": round(v["spend"] / v["budget_cost"], 4) if v["budget_cost"] else 0.0}
        for t, v in sorted(teams.items())
    ]

    return {
        "end": end_d.isoformat(),
        "window_days": window_days,
        "projects": entries,
        "teams": team_rows,
        "daily": sorted(daily.items()),
        "models": {k: round(v, 2) for k, v in sorted(models.items())},
        "totals": {
            "budget_cost": sum(e["budget_cost"] for e in entries),
            "spend": round(sum(e["spend"] for e in entries), 2),
        },
    }
