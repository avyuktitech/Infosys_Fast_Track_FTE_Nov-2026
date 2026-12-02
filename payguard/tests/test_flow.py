"""End-to-end graph tests (needs the real langgraph). Run: pytest -q"""
import os, time
os.environ["PAYGUARD_OFFLINE"] = "1"

from app.service import CaseService


def wait(svc, cid, timeout=10):
    t = time.time()
    while time.time() - t < timeout:
        v = svc.view(cid, detail=True)
        if v["status"] != "PROCESSING":
            return v
        time.sleep(0.05)
    raise AssertionError("timeout")


def pay(name, amount, ccy="INR", ref=""):
    return {"beneficiary": name, "amount": amount, "currency": ccy, "reference": ref, "purpose": ""}


def test_low_risk_auto_pays():
    svc = CaseService()
    v = wait(svc, svc.create_case(pay("Acme Supplies", 45_000, ref="INV-1021"), "kiran"))
    assert v["status"] == "PAID" and v["txn_id"]


def test_high_risk_needs_two_approvers_and_maker_checker():
    svc = CaseService()
    cid = svc.create_case(pay("Globex Logistics", 750_000, ref="INV-2044"), "meera")
    v = wait(svc, cid)
    assert v["status"] == "AWAITING_APPROVAL" and v["required_approvals"] == 2 and len(v["evidence"]) == 4
    try:
        svc.decide(cid, "meera", "approve", ""); raise AssertionError("maker approved own case")
    except PermissionError:
        pass
    svc.decide(cid, "asha", "approve", "invoice checked")
    v = wait(svc, cid)
    assert v["status"] == "AWAITING_APPROVAL"          # still needs a second approver
    svc.decide(cid, "rahul", "approve", "ok")
    assert wait(svc, cid)["status"] == "PAID"


def test_reject_stops_payment():
    svc = CaseService()
    cid = svc.create_case(pay("Initech Software", 12_000, "USD", "INV-3001"), "kiran")
    assert wait(svc, cid)["status"] == "AWAITING_APPROVAL"
    svc.decide(cid, "asha", "reject", "not expected")
    v = wait(svc, cid)
    assert v["status"] == "REJECTED" and not v["txn_id"]


def test_fuzzy_sanctions_blocks_after_investigation():
    svc = CaseService()
    v = wait(svc, svc.create_case(pay("Crimson Holding Co", 300_000), "kiran"))
    assert v["status"] == "BLOCKED"
