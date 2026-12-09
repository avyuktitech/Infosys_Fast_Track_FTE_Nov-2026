"""Intake scoring: feasibility matrix, quadrant, risk tier, ROI, token budget, decision."""
from __future__ import annotations

from .common import round_half_up

RATING_FIELDS = ("value", "data_readiness", "complexity", "risk", "effort")


def validate_project(p: dict) -> None:
    for key in ("name", "owner", "team"):
        if not str(p.get(key, "")).strip():
            raise ValueError(f"Project field '{key}' is required")
    for f in RATING_FIELDS:
        v = p.get(f)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 5:
            raise ValueError(f"Rating '{f}' must be an integer 1-5 (got {v!r})")


def validate_member(m: dict) -> None:
    for key in ("name", "role"):
        if not str(m.get(key, "")).strip():
            raise ValueError(f"Member field '{key}' is required")
    for f in ("expertise", "delivery", "collaboration"):
        v = m.get(f, 4)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 5:
            raise ValueError(f"Rating '{f}' must be an integer 1-5 (got {v!r})")


def weighted_score(p: dict, cfg: dict) -> int:
    w = cfg["weights"]
    raw = (
        p["value"] * w["value"]
        + p["data_readiness"] * w["data_readiness"]
        + (6 - p["complexity"]) * w["complexity"]
        + (6 - p["risk"]) * w["risk"]
        + (6 - p["effort"]) * w["effort"]
    )
    return round_half_up(raw * 20)


def feasibility(p: dict) -> float:
    return round((p["data_readiness"] + (6 - p["complexity"]) + (6 - p["effort"])) / 3, 2)


def quadrant(value: float, feas: float, threshold: float) -> str:
    if value >= threshold and feas >= threshold:
        return "Quick Win"
    if value >= threshold:
        return "Strategic Bet"
    if feas >= threshold:
        return "Fill-in"
    return "Deprioritize"


def risk_tier(risk: int) -> str:
    if risk >= 4:
        return "High"
    if risk == 3:
        return "Medium"
    return "Low"


def decision(score: int, tier: str, cfg: dict) -> str:
    d = cfg["decision"]
    if tier == "High" and score < d["approve"]:
        return "Defer"
    if score >= d["approve"]:
        return "Approve with conditions" if tier == "High" else "Approve"
    if score >= d["conditional"]:
        return "Approve with conditions"
    return "Reject"


def roi(p: dict) -> tuple[int, float]:
    """Year-1 ROI % and payback in months."""
    total = p["build_cost"] + p["run_cost_year"]
    roi_pct = round_half_up((p["benefit_year"] - total) / total * 100)
    net_monthly = (p["benefit_year"] - p["run_cost_year"]) / 12
    payback = round(p["build_cost"] / net_monthly, 1) if net_monthly > 0 else 999.0
    return roi_pct, payback


def blended_price(model: str, cfg: dict) -> float:
    m = cfg["models"][model]
    s = cfg["input_share"]
    return s * m["price_per_1m_input"] + (1 - s) * m["price_per_1m_output"]


def token_budget(p: dict, cfg: dict) -> dict:
    monthly_tokens = p["requests_per_day"] * p["tokens_per_request"] * 30
    budget_tokens = round(monthly_tokens * (1 + cfg["token_buffer"]))
    budget_cost = round(budget_tokens / 1_000_000 * blended_price(p["model"], cfg))
    return {
        "tokens_per_month": monthly_tokens,
        "budget_tokens": budget_tokens,
        "budget_cost": budget_cost,
    }


def enrich(p: dict, cfg: dict) -> dict:
    """Return the project plus every computed field."""
    out = dict(p)
    score = weighted_score(p, cfg)
    feas = feasibility(p)
    tier = risk_tier(p["risk"])
    roi_pct, payback = roi(p)
    out.update(
        weighted=score,
        feasibility=feas,
        quadrant=quadrant(p["value"], feas, cfg["quadrant_threshold"]),
        risk_tier=tier,
        roi_pct=roi_pct,
        payback_months=payback,
        decision=decision(score, tier, cfg),
        **token_budget(p, cfg),
    )
    return out


def enrich_all(projects: list[dict], cfg: dict) -> list[dict]:
    return [enrich(p, cfg) for p in projects]
