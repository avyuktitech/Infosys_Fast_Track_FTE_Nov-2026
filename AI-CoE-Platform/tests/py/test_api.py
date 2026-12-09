"""API tests run against a throw-away copy of the project data (COE_ROOT)."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        for d in ("config", "data"):
            shutil.copytree(ROOT / d, cls.tmp / d, ignore=shutil.ignore_patterns("seed"))
        cls._old = os.environ.get("COE_ROOT")
        os.environ["COE_ROOT"] = str(cls.tmp)
        from coe import server
        cls.srv = server.make_server("127.0.0.1", 0)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        if cls._old is None:
            os.environ.pop("COE_ROOT", None)
        else:
            os.environ["COE_ROOT"] = cls._old
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method="POST" if body is not None else "GET",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def test_health_and_lists(self):
        self.assertEqual(self.call("/health")[1]["status"], "ok")
        code, members = self.call("/api/members")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(members), 12)  # other tests may add members first
        self.assertIn("score", members[0])
        self.assertGreaterEqual(len(self.call("/api/projects")[1]), 8)
        self.assertIn("projects", self.call("/api/budget")[1])
        self.assertGreaterEqual(len(self.call("/api/reviews")[1]), 8)

    def test_add_member_then_duplicate(self):
        code, m = self.call("/api/members", {"name": "Test Person", "role": "QA Lead", "skills": ["Evals"]})
        self.assertEqual(code, 201)
        self.assertEqual(m["id"], 13)
        self.assertEqual(self.call("/api/members", {"name": "test person", "role": "QA"})[0], 409)
        self.assertEqual(self.call("/api/members", {"name": "", "role": "x"})[0], 400)

    def test_submit_project_scores_it(self):
        code, p = self.call("/api/projects", {
            "name": "Knowledge Search", "owner": "Neha Iyer", "team": "IT", "problem": "Enterprise search",
            "value": 4, "data_readiness": 4, "complexity": 2, "risk": 2, "effort": 2,
            "build_cost": 500000, "run_cost_year": 200000, "benefit_year": 1500000,
            "requests_per_day": 500, "tokens_per_request": 2000})
        self.assertEqual(code, 201)
        self.assertEqual(p["status"], "Intake")
        self.assertEqual(p["decision"], "Approve")
        self.assertEqual(self.call("/api/projects", {"name": "x", "owner": "y", "team": "z", "value": 9})[0], 400)

    def test_dashboard_html(self):
        with urllib.request.urlopen(self.base + "/") as r:
            html = r.read().decode()
        self.assertIn("Token budgets and chargeback", html)


if __name__ == "__main__":
    unittest.main()
