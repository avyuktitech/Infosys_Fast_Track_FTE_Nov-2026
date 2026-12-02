"""Deterministic risk rules. The LLM explains risk; it never decides it."""
from . import ledger
from .config import settings

APPROVALS_BY_LEVEL = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "BLOCKED": 0}
URGENT_WORDS = ("urgent", "immediately", "asap", "today only", "do not tell", "confidential")


def validate_payment(p: dict) -> list:
    errors = []
    if not str(p.get("beneficiary", "")).strip():
        errors.append("Beneficiary is required")
    if not isinstance(p.get("amount"), (int, float)) or p["amount"] <= 0:
        errors.append("Amount must be greater than zero")
    if p.get("currency") not in ledger.FX:
        errors.append(f"Unsupported currency {p.get('currency')}")
    return errors


def _level(score: int, blocked: bool) -> str:
    if blocked:
        return "BLOCKED"
    if score >= 60:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def _pack(base_score, base_reasons, amount_inr, blocked=False, extra=None, extra_reasons=None):
    reasons = list(base_reasons) + list(extra_reasons or [])
    score = min(100, base_score + (extra or 0))
    level = _level(score, blocked)
    return {"score": score, "level": level, "required_approvals": APPROVALS_BY_LEVEL[level],
            "reasons": reasons, "amount_inr": round(amount_inr),
            "base_score": base_score, "base_reasons": list(base_reasons), "blocked": blocked}


def _r(rule, points, detail, source="screen"):
    return {"rule": rule, "points": points, "detail": detail, "source": source}


def score(p: dict) -> dict:
    amount_inr = p["amount"] * ledger.FX[p["currency"]]
    if ledger.is_sanctioned(p["beneficiary"]):
        return _pack(100, [_r("sanctions_match", 100, "Beneficiary is on the sanctions watch list")], amount_inr, blocked=True)

    ben = ledger.lookup_beneficiary(p["beneficiary"])
    reasons, pts = [], 0

    def add(rule, points, detail):
        nonlocal pts
        pts += points
        reasons.append(_r(rule, points, detail))

    if amount_inr >= 1_000_000:
        add("amount_very_high", 40, "Amount is ₹10 lakh or more")
    elif amount_inr >= 250_000:
        add("amount_high", 25, "Amount is ₹2.5 lakh or more")
    elif amount_inr >= 50_000:
        add("amount_medium", 10, "Amount is ₹50,000 or more")

    if ben is None:
        add("new_beneficiary", 25, "Beneficiary has never been paid before")
    country = ben["country"] if ben else p.get("country", "IN")
    if country != "IN":
        add("international", 15, f"Cross-border payment to {country}")
    if ben and amount_inr >= 50_000 and amount_inr >= 4 * ben["avg_amount_inr"]:
        add("unusual_amount", 15, f"Amount is {amount_inr / ben['avg_amount_inr']:.1f}x the usual payment")
    if ledger.requester_total_today(p["requested_by"]) + amount_inr > settings.daily_limit_inr:
        add("daily_limit", 20, "Requester's daily limit would be exceeded")
    text = (p.get("purpose") or "").lower()
    if any(w in text for w in URGENT_WORDS):
        add("urgency_language", 10, "Purpose uses pressure or secrecy language")
    return _pack(pts, reasons, amount_inr)


def apply_evidence(risk: dict, evidence: list) -> dict:
    """Re-score using what the investigation found."""
    extra, extra_reasons, blocked = 0, [], risk.get("blocked", False)
    for e in evidence:
        r, tool = e["result"], e["tool"]
        if tool == "invoice_check":
            if not r["found"]:
                extra += 15; extra_reasons.append(_r("invoice_missing", 15, "No invoice on file for this reference", "investigation"))
            elif not r["vendor_match"]:
                extra += 25; extra_reasons.append(_r("invoice_vendor_mismatch", 25, "Invoice belongs to a different vendor", "investigation"))
            elif not r["amount_match"]:
                extra += 20; extra_reasons.append(_r("invoice_amount_mismatch", 20,
                                                     f"Invoice expects {r['expected_amount']:,.0f} {r['expected_currency']}", "investigation"))
        elif tool == "velocity_check" and r["payments_to_beneficiary_24h"] >= 3:
            extra += 15; extra_reasons.append(_r("high_velocity", 15, "3+ payments to this beneficiary in 24h", "investigation"))
        elif tool == "sanctions_recheck" and r["hit"]:
            blocked = True
            extra += 100
            extra_reasons.append(_r("sanctions_near_match", 100, f"Name closely matches {r['matched_entity']}", "investigation"))
    return _pack(risk["base_score"], risk["base_reasons"], risk["amount_inr"], blocked, extra, extra_reasons)
