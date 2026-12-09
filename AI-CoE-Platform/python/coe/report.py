"""Static HTML dashboard built from the shared JSON/CSV data."""
from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from . import budget, charts, governance, scoring, usage
from .common import (load_config, load_members, load_projects, member_color,
                     member_score, money, output_dir)

CSS = """
:root{--bg:#f1f5f9;--card:#fff;--ink:#0f172a;--mut:#64748b;--line:#e2e8f0}
@media (prefers-color-scheme:dark){:root{--bg:#0b1220;--card:#131c2e;--ink:#e5e7eb;--mut:#94a3b8;--line:#243049}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:'Segoe UI',Arial,sans-serif}
main{max-width:1200px;margin:0 auto;padding:20px}
.banner{background:linear-gradient(135deg,#1e3a8a,#7c3aed);color:#fff;padding:34px 20px 54px}
.banner h1{margin:0;font-size:34px}.banner p{margin:6px 0 0;color:#e0e7ff}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:-36px}
.stat,.card{background:var(--card);border-radius:12px;padding:14px 16px;box-shadow:0 2px 8px #0002}
.stat b{font-size:24px;display:block}.stat span{color:var(--mut);font-size:13px}
h2{margin:34px 0 12px;font-size:20px;border-left:5px solid #2563eb;padding-left:10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:14px}
.member{display:flex;gap:12px;align-items:flex-start}.mrole,.pprob{color:var(--mut);font-size:13px}
.bar{height:8px;background:var(--line);border-radius:6px;overflow:hidden;margin:4px 0}.fill{height:100%;border-radius:6px}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;font-weight:600}
.gold{background:#fef3c7;color:#92400e}.green{background:#dcfce7;color:#166534}
.amber{background:#fef9c3;color:#854d0e}.red{background:#fee2e2;color:#991b1b}.gray{background:#e2e8f0;color:#334155}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{padding:7px 8px;border-bottom:1px solid var(--line);text-align:left}
th{color:var(--mut);font-weight:600}.num{text-align:right}
.scorebig{font-size:32px;font-weight:800}.scorebig small{font-size:14px;color:var(--mut)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
.chart{width:100%;height:auto}footer{color:var(--mut);font-size:12px;text-align:center;padding:24px}
"""

LEVEL_CLASS = {"OK": "green", "WATCH": "amber", "WARNING": "amber", "BREACH": "red", "NO USAGE": "gray"}
DECISION_CLASS = {"Approve": "green", "Approve with conditions": "amber", "Defer": "amber", "Reject": "red"}
TIER_CLASS = {"High": "red", "Medium": "amber", "Low": "green"}
LEVEL_COLOR = {"OK": "#059669", "WATCH": "#d97706", "WARNING": "#ea580c", "BREACH": "#dc2626", "NO USAGE": "#94a3b8"}


def _bar(pct: float, color: str) -> str:
    return f'<div class="bar"><div class="fill" style="width:{min(100, round(pct))}%;background:{color}"></div></div>'


def build_html() -> str:
    cfg = load_config()
    members = load_members()
    projects = scoring.enrich_all(load_projects(), cfg)
    rep = budget.build_report(cfg, projects, usage.read_usage())
    by_name = {m["name"]: m for m in members}

    steer_pill = "<span class='pill gold'>Steering</span>"
    member_cards = "".join(
        f'<div class="card member">{charts.avatar_svg(m)}<div style="flex:1">'
        f'<b>{escape(m["name"])}</b> {steer_pill if m["steering"] else ""}'
        f'<div class="mrole">{escape(m["role"])} &middot; {escape(m["dept"])}</div>'
        f'<div class="mrole">{escape(", ".join(m["skills"]))}</div>'
        f'<div style="font-size:13px">CoE score <b>{member_score(m)}</b>/100</div>'
        f'{_bar(member_score(m), member_color(m["id"]))}'
        f'<div class="mrole">Expertise {m["expertise"]} &bull; Delivery {m["delivery"]} &bull; Collaboration {m["collaboration"]}</div>'
        f"</div></div>"
        for m in members
    )

    project_cards = ""
    for p in sorted(projects, key=lambda x: -x["weighted"]):
        owner = by_name.get(p["owner"])
        project_cards += (
            f'<div class="card"><div style="display:flex;justify-content:space-between;gap:8px">'
            f'<b>{escape(p["name"])}</b><span class="pill {DECISION_CLASS[p["decision"]]}">{escape(p["decision"])}</span></div>'
            f'<div class="pprob">{escape(p["problem"])}</div>'
            f'<div style="display:flex;align-items:center;gap:8px;font-size:13px;margin:6px 0">'
            f'{charts.avatar_svg(owner, 36) if owner else ""}<span>Owner <b>{escape(p["owner"])}</b> &middot; {escape(p["team"])}</span></div>'
            f'<div class="scorebig">{p["weighted"]}<small>/100</small></div>{_bar(p["weighted"], "#2563eb")}'
            f'<table><tr><td>Value</td><td class="num">{p["value"]}/5</td><td>Data</td><td class="num">{p["data_readiness"]}/5</td></tr>'
            f'<tr><td>Complexity</td><td class="num">{p["complexity"]}/5</td><td>Effort</td><td class="num">{p["effort"]}/5</td></tr>'
            f'<tr><td>Risk</td><td class="num">{p["risk"]}/5</td><td>Tier</td><td class="num"><span class="pill {TIER_CLASS[p["risk_tier"]]}">{p["risk_tier"]}</span></td></tr>'
            f'<tr><td>ROI Y1</td><td class="num">{p["roi_pct"]}%</td><td>Payback</td><td class="num">{p["payback_months"]} mo</td></tr></table>'
            f'<div class="pprob">{escape(p["quadrant"])} &middot; {escape(p["status"])} &middot; model {escape(p["model"])}</div></div>'
        )

    budget_rows = "".join(
        f'<tr><td>{escape(e["project"])}</td><td>{escape(e["team"])}</td><td>{escape(e["model"])}</td>'
        f'<td class="num">{money(e["budget_cost"])}</td><td class="num">{money(e["spend"])}</td>'
        f'<td class="num">{e["pct"] * 100:.0f}%</td><td class="num">{money(e["run_rate_month"])}</td>'
        f'<td><span class="pill {LEVEL_CLASS[e["level"]]}">{e["level"]}</span></td></tr>'
        for e in sorted(rep["projects"], key=lambda x: -x["pct"])
    )
    team_rows = "".join(
        f'<tr><td>{escape(t["team"])}</td><td class="num">{money(t["budget_cost"])}</td>'
        f'<td class="num">{money(t["spend"])}</td><td class="num">{money(t["variance"])}</td></tr>'
        for t in rep["teams"]
    )
    spend_bars = charts.bar_svg(
        [(e["project"], e["pct"] * 100, LEVEL_COLOR[e["level"]]) for e in sorted(rep["projects"], key=lambda x: -x["pct"]) if e["spend"] > 0],
        max_value=max(120, max((e["pct"] * 100 for e in rep["projects"]), default=0)),
        value_fmt=lambda v: f"{v:.0f}%",
    )
    daily = charts.line_svg([(d[5:], v) for d, v in rep["daily"]])

    review_rows = ""
    for p in sorted(projects, key=lambda x: x["risk"], reverse=True):
        for r in governance.build_reviews(p):
            cls = "green" if r["decision"] == "Approved" else "amber"
            review_rows += (
                f'<tr><td>{escape(r["project"])}</td><td>{r["reviewer"]}</td>'
                f'<td><span class="pill {cls}">{r["decision"]}</span></td><td>{escape(r["condition"])}</td></tr>'
            )
    top = max(projects, key=lambda x: x["risk"])
    check_rows = "".join(
        f'<tr><td>{escape(c["area"])}</td><td>{escape(c["question"])}</td>'
        f'<td><span class="pill {"green" if c["status"] == "Pass" else "red"}">{c["status"]}</span></td></tr>'
        for c in governance.checklist_status(top)
    )

    steering = sum(1 for m in members if m["steering"])
    avg_score = round(sum(p["weighted"] for p in projects) / len(projects))
    benefit = sum(p["benefit_year"] for p in projects if p["decision"] != "Reject")
    cur = cfg["currency"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/><title>AI CoE Dashboard</title>
<style>{CSS}</style></head><body>
<div class="banner"><h1>{escape(cfg["organization"])}</h1><p>Structure &middot; Intake &middot; Chargeback &middot; Governance</p></div>
<main>
<div class="stats">
<div class="stat"><b>{len(members)}</b><span>CoE members</span></div>
<div class="stat"><b>{steering}</b><span>Steering seats</span></div>
<div class="stat"><b>{len(projects)}</b><span>Projects</span></div>
<div class="stat"><b>{avg_score}/100</b><span>Avg project score</span></div>
<div class="stat"><b>{cur} {money(rep["totals"]["spend"])}</b><span>Token spend, last {rep["window_days"]}d</span></div>
<div class="stat"><b>{cur} {money(benefit)}</b><span>Annual benefit pipeline</span></div>
</div>
<h2>Team and roles</h2><div class="grid">{member_cards}</div>
<h2>Projects: intake score, ROI and decision</h2><div class="grid">{project_cards}</div>
<h2>Value vs feasibility (colour = risk tier)</h2>
<div class="two"><div class="card">{charts.quadrant_svg(projects, cfg["quadrant_threshold"])}</div>
<div class="card"><b>Reading the chart</b><p class="pprob">Top-right are quick wins. Top-left are strategic bets that need data or engineering effort. Red dots carry high risk and need conditional legal, ethics and security sign-off.</p>
<p class="pprob">Weights: value {cfg["weights"]["value"]:.0%}, data readiness {cfg["weights"]["data_readiness"]:.0%}, low complexity {cfg["weights"]["complexity"]:.0%}, low risk {cfg["weights"]["risk"]:.0%}, low effort {cfg["weights"]["effort"]:.0%}.</p></div></div>
<h2>Token budgets and chargeback ({cur}, last {rep["window_days"]} days to {rep["end"]})</h2>
<div class="two"><div class="card">{spend_bars}</div><div class="card"><b>Daily CoE spend</b>{daily}</div></div>
<div class="card" style="margin-top:14px"><table><tr><th>Project</th><th>Team</th><th>Model</th><th class="num">Budget</th><th class="num">Spend</th><th class="num">Used</th><th class="num">Run-rate / mo</th><th>Alert</th></tr>{budget_rows}</table></div>
<div class="card" style="margin-top:14px"><b>Team chargeback</b><table><tr><th>Team</th><th class="num">Budget</th><th class="num">Spend</th><th class="num">Variance</th></tr>{team_rows}</table></div>
<h2>Cross-functional review sign-offs</h2>
<div class="card"><table><tr><th>Project</th><th>Reviewer</th><th>Decision</th><th>Condition</th></tr>{review_rows}</table></div>
<div class="card" style="margin-top:14px"><b>Review checklist for the highest-risk project: {escape(top["name"])}</b> <span class="pill {TIER_CLASS[top["risk_tier"]]}">{top["risk_tier"]}</span>
<p class="pprob">{governance.REVIEW_DEPTH[top["risk_tier"]]}</p><table><tr><th>Area</th><th>Question</th><th>Status</th></tr>{check_rows}</table></div>
</main><footer>Generated by the AI CoE Platform (Python) on {datetime.now():%d %b %Y, %H:%M} &middot; sample data for training</footer>
</body></html>"""


def write_dashboard(path: Path | None = None) -> Path:
    path = Path(path) if path else output_dir() / "dashboard-python.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_html(), encoding="utf-8")
    return path
