"""Pure-Python tests: risk rules, planner and tools. Run: pytest -q"""
import os
os.environ["PAYGUARD_OFFLINE"] = "1"

from app import planner, risk, tools, ledger


def pay(name, amount, ccy="INR", ref="", purpose=""):
    return {"beneficiary": name, "amount": amount, "currency": ccy, "reference": ref,
            "purpose": purpose, "requested_by": "kiran"}


def test_low_risk_known_vendor():
    r = risk.score(pay("Acme Supplies", 45_000, ref="INV-1021"))
    assert r["level"] == "LOW" and r["required_approvals"] == 0


def test_medium_then_high_after_invoice_mismatch():
    p = pay("Globex Logistics", 750_000, ref="INV-2044")
    r = risk.score(p)
    assert r["level"] == "MEDIUM"
    ev = [{"tool": "invoice_check", "result": tools.run("invoice_check", p)}]
    r2 = risk.apply_evidence(r, ev)
    assert r2["level"] == "HIGH" and r2["required_approvals"] == 2


def test_sanctions_exact_and_fuzzy():
    assert risk.score(pay("Crimson Holdings Ltd", 1000))["level"] == "BLOCKED"
    p = pay("Crimson Holding Co", 300_000)
    r = risk.score(p)
    assert r["level"] == "MEDIUM"
    ev = [{"tool": "sanctions_recheck", "result": tools.run("sanctions_recheck", p)}]
    assert risk.apply_evidence(r, ev)["level"] == "BLOCKED"


def test_planner_splits_instruction():
    out = planner.parse_rules("Pay 45,000 INR to Acme Supplies for INV-1021 and 750,000 INR to Globex Logistics for INV-2044")
    assert len(out) == 2
    assert out[0]["beneficiary"] == "Acme Supplies" and out[0]["amount"] == 45000 and out[0]["reference"] == "INV-1021"
    assert out[1]["beneficiary"] == "Globex Logistics" and out[1]["amount"] == 750000


def test_planner_currency_and_units():
    p = planner.parse_rules("Send $12,000 to Initech Software for INV-3001")[0]
    assert p["currency"] == "USD" and p["amount"] == 12000
    q = planner.parse_rules("Pay 5 lakh to Nova Traders for stock")[0]
    assert q["amount"] == 500000 and q["currency"] == "INR" and q["beneficiary"] == "Nova Traders"
