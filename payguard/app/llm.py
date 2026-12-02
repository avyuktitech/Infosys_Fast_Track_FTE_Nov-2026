"""Thin LLM layer with rule-based fallbacks, so the app also runs fully offline."""
import json
import logging
import re

from .config import settings

log = logging.getLogger("payguard.llm")
_client = None


def mode() -> str:
    return "azure" if settings.llm_enabled else "offline"


def _get_client():
    global _client
    if _client is None:
        from langchain_openai import AzureChatOpenAI
        _client = AzureChatOpenAI(
            azure_deployment=settings.deployment, azure_endpoint=settings.endpoint,
            api_key=settings.api_key, api_version=settings.api_version,
            timeout=30, max_retries=1,
        )
    return _client


def ask(system: str, user: str):
    if not settings.llm_enabled:
        return None
    try:
        return _get_client().invoke([("system", system), ("user", user)]).content
    except Exception as exc:  # network, auth, quota: fall back instead of failing the payment flow
        log.warning("LLM call failed, using fallback: %s", exc)
        return None


def ask_json(system: str, user: str):
    text = ask(system, user)
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


_THOUGHTS = {
    "beneficiary_history": "Check whether this vendor is established and what a normal payment looks like.",
    "invoice_check": "Verify the payment against the invoice on file.",
    "velocity_check": "Look for unusual frequency or a breached daily limit.",
    "sanctions_recheck": "Run a fuzzy sanctions check in case the name is slightly altered.",
}


def choose_tool(payment: dict, risk: dict, evidence: list, tools: dict, used: list) -> dict:
    """One step of the reasoning loop: pick the next tool, or DONE."""
    remaining = [t for t in tools if t not in used]
    if not remaining:
        return {"tool": "DONE", "reason": "All investigation tools have been used."}
    data = ask_json(
        "You are a payment-risk investigator. Choose the single most useful next tool, or DONE if the "
        "evidence is enough. Reply with JSON only: {\"tool\": \"<name or DONE>\", \"reason\": \"<one sentence>\"}.",
        json.dumps({"payment": payment, "risk_so_far": {"score": risk["score"], "level": risk["level"],
                    "reasons": [r["detail"] for r in risk["reasons"]]},
                    "evidence": evidence, "available_tools": {t: tools[t] for t in remaining}}, default=str),
    )
    if data and data.get("tool") in remaining + ["DONE"]:
        if data["tool"] == "DONE" and len(used) < 2:
            pass  # require at least two checks before stopping early
        else:
            return {"tool": data["tool"], "reason": str(data.get("reason", ""))[:240] or _THOUGHTS.get(data["tool"], "")}
    return {"tool": remaining[0], "reason": _THOUGHTS[remaining[0]]}


def summarize(payment: dict, risk: dict, evidence: list) -> str:
    facts = {"payment": payment, "risk": {"score": risk["score"], "level": risk["level"],
             "reasons": [r["detail"] for r in risk["reasons"]]}, "evidence": evidence}
    text = ask(
        "You write briefings for a bank payment approver. In 3 short sentences: what the payment is, "
        "the main risk factors, and a recommendation (approve, reject or approve with care). "
        "Use only the facts given. No markdown.",
        json.dumps(facts, default=str),
    )
    if text:
        return text.strip()
    top = "; ".join(r["detail"] for r in sorted(risk["reasons"], key=lambda r: -r["points"])[:3]) or "no risk factors found"
    advice = {"LOW": "Safe to release.", "MEDIUM": "Approve if the business reason is confirmed.",
              "HIGH": "Review the invoice and beneficiary before approving.", "BLOCKED": "Do not release."}[risk["level"]]
    return (f"{payment['currency']} {payment['amount']:,.2f} to {payment['beneficiary']} scored {risk['score']} "
            f"({risk['level']}). Main factors: {top}. {advice}")
