"""Task decomposition: turn a free-text instruction into separate payment tasks."""
import re

from . import llm

_SPLIT = re.compile(
    r"(?:\n+|;|\s+and\s+(?=(?:pay|send|transfer)\b|(?:rs\.?|inr|usd|eur|[$₹€])?\s*\d))", re.I)
_AMOUNT = re.compile(
    r"(?:(rs\.?|inr|usd|eur|[$₹€])\s*)?(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|k|m|million)?\s*(inr|usd|eur|rupees?|dollars?|euros?)?",
    re.I)
_BENEFICIARY = re.compile(
    r"\bto\s+(.+?)(?=\s+(?:for|towards|against|ref|reference|invoice|inv|via|by)\b|[,;]|\.(?:\s|$)|$)", re.I)
_REF = re.compile(r"\b(INV-\d+)\b", re.I)
_PURPOSE = re.compile(r"\b(?:for|towards|against)\s+(.+)$", re.I)
_CCY = {"$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD", "₹": "INR", "rs": "INR", "rs.": "INR",
        "inr": "INR", "rupee": "INR", "rupees": "INR", "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR"}
_MULT = {"lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "k": 1e3, "m": 1e6, "million": 1e6}


def parse_segment(seg: str):
    seg = seg.strip().strip(".")
    ref = _REF.search(seg)
    clean = _REF.sub(" ", seg)
    m = _AMOUNT.search(clean)
    b = _BENEFICIARY.search(seg)
    if not m or not b:
        return None
    amount = float(m.group(2).replace(",", "")) * _MULT.get((m.group(3) or "").lower(), 1)
    ccy = _CCY.get((m.group(1) or "").lower()) or _CCY.get((m.group(4) or "").lower()) or "INR"
    purpose = _PURPOSE.search(seg)
    return {"beneficiary": b.group(1).strip(), "amount": amount, "currency": ccy,
            "purpose": purpose.group(1).strip() if purpose else "", "reference": ref.group(1).upper() if ref else ""}


def parse_rules(text: str) -> list:
    return [p for p in (parse_segment(s) for s in _SPLIT.split(text) if s and s.strip()) if p]


def plan_instruction(text: str) -> dict:
    """Returns {'payments': [...], 'method': 'ai' | 'rules'}."""
    data = llm.ask_json(
        "Split the instruction into separate payments. Reply with JSON only: "
        "{\"payments\": [{\"beneficiary\": str, \"amount\": number, \"currency\": \"INR\"|\"USD\"|\"EUR\", "
        "\"purpose\": str, \"reference\": str}]}. Use an empty string when a field is missing. "
        "Expand amounts like 5 lakh to 500000.", text)
    if data and isinstance(data.get("payments"), list):
        out = []
        for p in data["payments"]:
            try:
                item = {"beneficiary": str(p["beneficiary"]).strip(), "amount": float(p["amount"]),
                        "currency": str(p.get("currency") or "INR").upper(),
                        "purpose": str(p.get("purpose") or ""), "reference": str(p.get("reference") or "").upper()}
            except (KeyError, TypeError, ValueError):
                continue
            if item["beneficiary"] and item["amount"] > 0:
                out.append(item)
        if out:
            return {"payments": out, "method": "ai"}
    return {"payments": parse_rules(text), "method": "rules"}
