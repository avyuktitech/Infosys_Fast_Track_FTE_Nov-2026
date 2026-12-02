"""In-memory demo ledger: beneficiaries, invoices, sanctions list and posted payments."""
import re
import threading
from datetime import datetime, timedelta, timezone

FX = {"INR": 1.0, "USD": 83.0, "EUR": 90.0}   # demo rates to INR
_lock = threading.RLock()

BENEFICIARIES = {
    "acme supplies": {"name": "Acme Supplies", "account": "5010 0011 2233", "country": "IN",
                      "past_payments": 14, "avg_amount_inr": 40_000, "first_paid": "2023-04-12"},
    "globex logistics": {"name": "Globex Logistics", "account": "6120 4455 9087", "country": "IN",
                         "past_payments": 6, "avg_amount_inr": 150_000, "first_paid": "2024-01-20"},
    "initech software": {"name": "Initech Software", "account": "US33 0021 8890", "country": "US",
                         "past_payments": 3, "avg_amount_inr": 900_000, "first_paid": "2024-09-03"},
}
INVOICES = {
    "INV-1021": {"vendor": "acme supplies", "amount": 45_000, "currency": "INR"},
    "INV-2044": {"vendor": "globex logistics", "amount": 700_000, "currency": "INR"},
    "INV-3001": {"vendor": "initech software", "amount": 12_000, "currency": "USD"},
}
SANCTIONED = ["crimson holdings ltd", "northwind shell trading"]
_STOP = {"ltd", "limited", "co", "inc", "llc", "pvt", "the", "and", "corp", "company"}

_transactions: list = []
_counter = {"n": 100000}


def norm(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (name or "").lower())).strip()


def _tokens(name: str) -> set:
    return {t[:-1] if t.endswith("s") and len(t) > 3 else t for t in norm(name).split() if t not in _STOP}


def lookup_beneficiary(name: str):
    key = norm(name)
    return BENEFICIARIES.get(key)


def get_invoice(ref: str):
    return INVOICES.get((ref or "").upper().strip())


def is_sanctioned(name: str) -> bool:
    return norm(name) in SANCTIONED


def sanctions_fuzzy_hit(name: str):
    """Near-match screening: two or more shared name tokens with a listed entity."""
    mine = _tokens(name)
    for entry in SANCTIONED:
        if len(mine & _tokens(entry)) >= 2:
            return entry.title()
    return None


def post_payment(payment: dict, case_id: str) -> dict:
    with _lock:
        _counter["n"] += 1
        txn = {
            "id": f"TXN-{_counter['n']}", "case_id": case_id,
            "beneficiary": payment["beneficiary"], "amount": payment["amount"],
            "currency": payment["currency"],
            "amount_inr": payment["amount"] * FX[payment["currency"]],
            "requested_by": payment["requested_by"],
            "ts": datetime.now(timezone.utc),
        }
        _transactions.append(txn)
        return {**txn, "ts": txn["ts"].isoformat(timespec="seconds")}


def payments_last_24h(name: str) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    with _lock:
        return sum(1 for t in _transactions if norm(t["beneficiary"]) == norm(name) and t["ts"] >= cutoff)


def requester_total_today(user_id: str) -> float:
    today = datetime.now(timezone.utc).date()
    with _lock:
        return sum(t["amount_inr"] for t in _transactions if t["requested_by"] == user_id and t["ts"].date() == today)


def recent_transactions(limit: int = 20) -> list:
    with _lock:
        rows = sorted(_transactions, key=lambda t: t["ts"], reverse=True)[:limit]
        return [{**t, "ts": t["ts"].isoformat(timespec="seconds")} for t in rows]


def reset() -> None:
    with _lock:
        _transactions.clear()
