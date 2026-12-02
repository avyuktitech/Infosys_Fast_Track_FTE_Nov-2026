"""Investigation tools the AI agent can call during the reasoning loop."""
from . import ledger
from .config import settings


def beneficiary_history(p: dict) -> dict:
    ben = ledger.lookup_beneficiary(p["beneficiary"])
    if not ben:
        return {"known": False, "past_payments": 0, "note": "Beneficiary has never been paid before."}
    return {"known": True, "past_payments": ben["past_payments"], "avg_amount_inr": ben["avg_amount_inr"],
            "first_paid": ben["first_paid"], "country": ben["country"]}


def invoice_check(p: dict) -> dict:
    ref = p.get("reference", "")
    inv = ledger.get_invoice(ref) if ref else None
    if not inv:
        return {"found": False, "reference": ref or None, "note": "No matching invoice on file."}
    vendor_ok = ledger.norm(p["beneficiary"]) == inv["vendor"]
    same_currency = inv["currency"] == p["currency"]
    amount_ok = same_currency and abs(inv["amount"] - p["amount"]) < 0.01
    return {"found": True, "reference": ref, "expected_amount": inv["amount"], "expected_currency": inv["currency"],
            "amount_match": amount_ok, "vendor_match": vendor_ok}


def velocity_check(p: dict) -> dict:
    return {"payments_to_beneficiary_24h": ledger.payments_last_24h(p["beneficiary"]),
            "requester_total_today_inr": round(ledger.requester_total_today(p["requested_by"])),
            "daily_limit_inr": settings.daily_limit_inr}


def sanctions_recheck(p: dict) -> dict:
    hit = ledger.sanctions_fuzzy_hit(p["beneficiary"])
    return {"hit": bool(hit), "matched_entity": hit, "list": "Internal watch list (demo)"}


TOOLS = {
    "beneficiary_history": {"fn": beneficiary_history, "description": "Past payments and typical amount for this beneficiary."},
    "invoice_check": {"fn": invoice_check, "description": "Compare the payment with the invoice on file."},
    "velocity_check": {"fn": velocity_check, "description": "Recent payment frequency and the requester's daily total."},
    "sanctions_recheck": {"fn": sanctions_recheck, "description": "Fuzzy sanctions screening of the beneficiary name."},
}


def describe() -> dict:
    return {k: v["description"] for k, v in TOOLS.items()}


def run(name: str, payment: dict) -> dict:
    return TOOLS[name]["fn"](payment)
