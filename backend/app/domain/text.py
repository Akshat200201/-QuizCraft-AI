"""Text normalisation and similarity helpers."""

import re
import unicodedata
from difflib import SequenceMatcher

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WS = re.compile("[ \t\u00a0]+")  # spaces, tabs, non-breaking spaces
_MANY_NEWLINES = re.compile(r"\n{3,}")
_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def clean_text(value: str) -> str:
    """Unicode-normalise, strip control characters and collapse runs of spaces."""
    value = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    value = _CONTROL_CHARS.sub("", value)
    value = "\n".join(_WS.sub(" ", line).strip() for line in value.split("\n"))
    return _MANY_NEWLINES.sub("\n\n", value).strip()


def fingerprint(value: str) -> str:
    """Lower-case alphanumeric form used for duplicate and excerpt matching."""
    return _NON_ALNUM.sub(" ", unicodedata.normalize("NFKC", value).lower()).strip()


def similarity(a: str, b: str) -> float:
    fa, fb = fingerprint(a), fingerprint(b)
    if not fa or not fb:
        return 0.0
    if fa == fb:
        return 1.0
    return SequenceMatcher(None, fa, fb, autojunk=False).ratio()


NEAR_DUPLICATE_THRESHOLD = 0.9


def is_near_duplicate(candidate: str, existing: list[str]) -> bool:
    return any(similarity(candidate, other) >= NEAR_DUPLICATE_THRESHOLD for other in existing)
