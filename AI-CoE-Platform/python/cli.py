#!/usr/bin/env python3
"""AI CoE command line.

  python python/cli.py seed [--days 60] [--seed 42] [--end 2026-12-09]
  python python/cli.py score [--json]
  python python/cli.py budget [--json]
  python python/cli.py reviews
  python python/cli.py report [--open]
  python python/cli.py add-member --name "X Y" --role "ML Engineer" [--dept D] [--skills a,b] [--steering]
  python python/cli.py serve [--port 8080]
"""
from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from coe import budget, governance, report, scoring, usage  # noqa: E402
from coe.common import (load_config, load_members, load_projects, member_score,  # noqa: E402
                        money, save_members)


def bar(value: float, maximum: float, width: int = 20) -> str:
    n = max(0, min(width, round(value / maximum * width)))
    return "#" * n + "." * (width - n)


def cmd_seed(a):
    end = date.fromisoformat(a.end) if a.end else None
    path = usage.simulate(end=end, days=a.days, seed=a.seed)
    print(f"Wrote {path}")


def cmd_score(a):
    cfg = load_config()
    projects = scoring.enrich_all(load_projects(), cfg)
    if a.json:
        print(json.dumps(projects, indent=2))
        return
    print(f"{'Project':<26}{'Score':>6}  {'Bar':<20} {'Quadrant':<14}{'Risk':<7}{'ROI%':>6}{'Payback':>8}  Decision")
    for p in sorted(projects, key=lambda x: -x["weighted"]):
        print(f"{p['name']:<26}{p['weighted']:>6}  {bar(p['weighted'], 100):<20} {p['quadrant']:<14}"
              f"{p['risk_tier']:<7}{p['roi_pct']:>6}{p['payback_months']:>8}  {p['decision']}")


def cmd_budget(a):
    cfg = load_config()
    projects = scoring.enrich_all(load_projects(), cfg)
    rep = budget.build_report(cfg, projects, usage.read_usage())
    if a.json:
        print(json.dumps(rep, indent=2))
        return
    print(f"Window: last {rep['window_days']} days to {rep['end']}  ({cfg['currency']})")
    print(f"{'Project':<26}{'Budget':>10}{'Spend':>10}{'Used':>6}  {'Bar':<20} Alert")
    for e in sorted(rep["projects"], key=lambda x: -x["pct"]):
        print(f"{e['project']:<26}{money(e['budget_cost']):>10}{money(e['spend']):>10}"
              f"{e['pct'] * 100:>5.0f}%  {bar(min(e['pct'], 1.2), 1.2):<20} {e['level']}")
    print(f"\nTotal budget {money(rep['totals']['budget_cost'])} | spend {money(rep['totals']['spend'])}")


def cmd_reviews(_a):
    cfg = load_config()
    for p in scoring.enrich_all(load_projects(), cfg):
        reviews = governance.build_reviews(p)
        print(f"\n{p['name']}  [{p['risk_tier']} risk]  {governance.REVIEW_DEPTH[p['risk_tier']]}  -> {governance.sign_off_status(reviews)}")
        for r in reviews:
            print(f"   {r['reviewer']:<9}{r['decision']:<12}{r['condition']}")


def cmd_report(a):
    path = report.write_dashboard()
    print(f"Dashboard written: {path}")
    if a.open:
        webbrowser.open(path.as_uri())


def cmd_add_member(a):
    members = load_members()
    member = {
        "id": max((m["id"] for m in members), default=0) + 1, "name": a.name, "role": a.role,
        "dept": a.dept, "skills": [s.strip() for s in a.skills.split(",") if s.strip()],
        "steering": a.steering, "expertise": a.expertise, "delivery": a.delivery,
        "collaboration": a.collaboration, "joined": date.today().isoformat(),
    }
    scoring.validate_member(member)
    members.append(member)
    save_members(members)
    print(f"Added {member['name']} ({member['role']}) score {member_score(member)}/100")


def cmd_serve(a):
    from coe import server
    server.serve(a.host, a.port)


def main(argv=None):
    ap = argparse.ArgumentParser(description="AI Center of Excellence CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("seed", help="generate simulated token usage CSV")
    s.add_argument("--days", type=int, default=60)
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--end", help="last date, YYYY-MM-DD (default today)")
    s.set_defaults(fn=cmd_seed)

    s = sub.add_parser("score", help="feasibility, ROI and decisions")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("budget", help="token budget and chargeback")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_budget)

    sub.add_parser("reviews", help="review sign-offs").set_defaults(fn=cmd_reviews)

    s = sub.add_parser("report", help="write the HTML dashboard")
    s.add_argument("--open", action="store_true")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("add-member", help="add a CoE member")
    s.add_argument("--name", required=True)
    s.add_argument("--role", required=True)
    s.add_argument("--dept", default="AI CoE")
    s.add_argument("--skills", default="")
    s.add_argument("--steering", action="store_true")
    s.add_argument("--expertise", type=int, default=4)
    s.add_argument("--delivery", type=int, default=4)
    s.add_argument("--collaboration", type=int, default=4)
    s.set_defaults(fn=cmd_add_member)

    s = sub.add_parser("serve", help="REST API + live dashboard")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8080)
    s.set_defaults(fn=cmd_serve)

    args = ap.parse_args(argv)
    try:
        args.fn(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
