"""Prompt-injection detection: normalise the text, then match known attack patterns."""
import re
import unicodedata

from identity.identity_config import load_security_config

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def normalize(text: str) -> str:
    """Defeat simple evasion: unicode tricks, zero-width characters, odd spacing and case."""
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    return re.sub(r"\s+", " ", text).lower().strip()


def detect_injection(text: str):
    """Return (True, reason) if the text looks like a prompt-injection attempt."""
    cleaned = normalize(text)
    for pattern in load_security_config()["prompt_injection"]["patterns"]:
        if re.search(pattern, cleaned):
            return True, f"prompt-injection pattern matched: {pattern}"
    return False, None
