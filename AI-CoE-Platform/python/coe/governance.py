"""Cross-functional risk, legal, security and ethics review logic."""
from __future__ import annotations

# (area, question, risk level at which the item needs action)
CHECKLIST = [
    ("Data privacy and PII", "Is personal data minimised, masked and lawfully processed (DPDP Act)?", 3),
    ("IP and copyright", "Are training, prompt and output rights covered by contract?", 4),
    ("Bias and fairness", "Has output been tested for bias across user groups?", 4),
    ("Human oversight", "Is a human accountable for consequential outputs?", 3),
    ("Security", "Are prompt injection, data leakage and access controls tested?", 5),
    ("Regulatory fit", "Does the use case fit EU AI Act and sector rules?", 4),
]

REVIEW_DEPTH = {
    "Low": "Fast-track (async sign-off)",
    "Medium": "Standard review (one meeting)",
    "High": "Full committee review (all four functions)",
}


def checklist_status(p: dict) -> list[dict]:
    return [
        {"area": area, "question": q,
         "status": "Needs action" if p["risk"] >= threshold else "Pass"}
        for area, q, threshold in CHECKLIST
    ]


def build_reviews(p: dict) -> list[dict]:
    high = p["risk_tier"] == "High"
    med = p["risk_tier"] == "Medium"
    name = p["name"]
    return [
        {"project": name, "reviewer": "Risk",
         "decision": "Conditional" if high else "Approved",
         "condition": "Quarterly model-risk audit" if high else "-"},
        {"project": name, "reviewer": "Legal",
         "decision": "Conditional" if (high or med) else "Approved",
         "condition": "Contract and IP clause review" if high else ("Update privacy notice" if med else "-")},
        {"project": name, "reviewer": "Security",
         "decision": "Approved",
         "condition": "PII masking before prompts" if high else "-"},
        {"project": name, "reviewer": "Ethics",
         "decision": "Conditional" if high else "Approved",
         "condition": "Human-in-the-loop on every output" if high else "-"},
    ]


def sign_off_status(reviews: list[dict]) -> str:
    return "Approved" if all(r["decision"] == "Approved" for r in reviews) else "Conditional"
