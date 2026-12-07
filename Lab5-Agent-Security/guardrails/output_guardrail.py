"""Output guardrail: runs on the agent's reply BEFORE it is shown to the user."""
import re

from identity.identity_config import load_security_config


def redact_pii(text: str):
    """Mask PII. Returns (redacted_text, labels_found)."""
    found = []
    for label, pattern in load_security_config()["output"]["pii_patterns"].items():
        text, count = re.subn(pattern, f"[REDACTED-{label}]", text)
        if count:
            found.append(label)
    return text, found


def check_output(text: str):
    """Return (safe_text, findings). Withholds the whole reply if a secret marker appears."""
    for marker in load_security_config()["output"]["secret_markers"]:
        if marker.lower() in text.lower():
            return "[BLOCKED] Response withheld: possible secret leakage.", ["SECRET"]
    return redact_pii(text)
