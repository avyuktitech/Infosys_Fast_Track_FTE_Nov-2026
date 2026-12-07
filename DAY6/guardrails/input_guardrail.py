"""Input guardrail: runs on every user message BEFORE it reaches the model."""
import re

from guardrails.prompt_injection import detect_injection
from identity.identity_config import load_security_config


def check_input(text: str):
    """Return (allowed, reason)."""
    config = load_security_config()
    cfg = config["input"]

    if not text or not text.strip():
        return False, "empty input"
    if len(text) > cfg["max_length"]:
        return False, f"input too long ({len(text)} > {cfg['max_length']} characters)"

    lowered = text.lower()
    for keyword in cfg["blocked_keywords"]:
        if keyword in lowered:
            return False, f"blocked request: '{keyword}'"

    patterns = config["output"]["pii_patterns"]
    for label in cfg["block_pii_types"]:
        if re.search(patterns[label], text):
            return False, f"{label} number found in input; do not share it in chat"

    flagged, reason = detect_injection(text)
    if flagged:
        return False, reason

    return True, None
