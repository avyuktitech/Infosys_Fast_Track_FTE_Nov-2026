import os
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))

from coe import budget, governance, scoring, usage  # noqa: E402
from coe.common import load_config, load_projects, round_half_up  # noqa: E402


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.by_id = {p["id"]: scoring.enrich(p, self.cfg) for p in load_projects()}

    def test_round_half_up(self):
        self.assertEqual(round_half_up(2.5), 3)
        self.assertEqual(round_half_up(166.666), 167)

    def test_quick_win_triage(self):
        p = self.by_id["P-001"]
        self.assertEqual(p["weighted"], 86)
        self.assertEqual(p["feasibility"], 4.0)
        self.assertEqual(p["quadrant"], "Quick Win")
        self.assertEqual(p["risk_tier"], "Low")
        self.assertEqual(p["decision"], "Approve")
        self.assertEqual(p["roi_pct"], 167)
        self.assertEqual(p["payback_months"], 3.4)

    def test_high_risk_is_deferred(self):
        p = self.by_id["P-004"]
        self.assertEqual(p["weighted"], 60)
        self.assertEqual(p["risk_tier"], "High")
        self.assertEqual(p["decision"], "Defer")
        self.assertEqual(p["quadrant"], "Strategic Bet")

    def test_low_score_rejected(self):
        self.assertEqual(self.by_id["P-005"]["decision"], "Reject")

    def test_token_budget_formula(self):
        p = self.by_id["P-001"]
        self.assertEqual(p["tokens_per_month"], 2000 * 1500 * 30)
        self.assertEqual(p["budget_tokens"], round(p["tokens_per_month"] * 1.25))
        # small model blended price = 0.7*40 + 0.3*160 = 76 per 1M tokens
        self.assertEqual(p["budget_cost"], round(p["budget_tokens"] / 1e6 * 76))

    def test_validation(self):
        bad = dict(load_projects()[0], risk=9)
        with self.assertRaises(ValueError):
            scoring.validate_project(bad)
        with self.assertRaises(ValueError):
            scoring.validate_member({"name": "", "role": "x"})


class GovernanceTests(unittest.TestCase):
    def test_reviews_follow_risk_tier(self):
        cfg = load_config()
        projects = {p["id"]: scoring.enrich(p, cfg) for p in load_projects()}
        low = governance.build_reviews(projects["P-001"])
        high = governance.build_reviews(projects["P-004"])
        self.assertEqual(governance.sign_off_status(low), "Approved")
        self.assertEqual(governance.sign_off_status(high), "Conditional")
        self.assertEqual(len(high), 4)

    def test_checklist_needs_action_for_high_risk(self):
        cfg = load_config()
        p = scoring.enrich(next(x for x in load_projects() if x["id"] == "P-004"), cfg)
        statuses = {c["status"] for c in governance.checklist_status(p)}
        self.assertEqual(statuses, {"Needs action"})


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_simulation_is_deterministic(self):
        a = usage.simulate(end=date(2026, 12, 9), seed=7, out=self.tmp / "a.csv")
        b = usage.simulate(end=date(2026, 12, 9), seed=7, out=self.tmp / "b.csv")
        self.assertEqual(a.read_text(), b.read_text())

    def test_alerts(self):
        cfg = load_config()
        path = usage.simulate(end=date(2026, 12, 9), seed=42, out=self.tmp / "u.csv")
        projects = scoring.enrich_all(load_projects(), cfg)
        rep = budget.build_report(cfg, projects, usage.read_usage(path))
        by = {e["project_id"]: e for e in rep["projects"]}
        self.assertEqual(by["P-003"]["level"], "BREACH")
        self.assertEqual(by["P-004"]["level"], "NO USAGE")  # deferred, never ran
        self.assertGreater(rep["totals"]["spend"], 0)
        self.assertEqual(len(rep["daily"]), 30)

    def test_alert_level_boundaries(self):
        t = [0.5, 0.8, 1.0]
        self.assertEqual(budget.alert_level(0.49, t), "OK")
        self.assertEqual(budget.alert_level(0.5, t), "WATCH")
        self.assertEqual(budget.alert_level(0.8, t), "WARNING")
        self.assertEqual(budget.alert_level(1.0, t), "BREACH")


if __name__ == "__main__":
    unittest.main()
