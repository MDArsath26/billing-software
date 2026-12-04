import re
from typing import Optional

E164_PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")
LOCAL_IN_10_RE = re.compile(r"^[6-9]\d{9}$")
LOCAL_IN_010_RE = re.compile(r"^0([6-9]\d{9})$")
PHONE_CANDIDATE_RE = re.compile(r"^\+?[\d\s\-().]{7,20}$")


def normalize_email(raw: Optional[str]) -> Optional[str]:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip().lower()
    return cleaned or None


def normalize_phone(raw: Optional[str], default_country_code: str = "+91") -> Optional[str]:
    """Normalize a phone string to canonical E.164 format.

    Country-code assumption: unprefixed 10-digit mobile numbers starting with 6-9
    (or 0 + 10 digits) default to India (+91). International numbers must include
    an explicit '+' (or '00') prefix so foreign numbers are preserved intact.
    """
    if not isinstance(raw, str):
        return None
    stripped = re.sub(r"[\s\-().]", "", raw.strip())
    if not stripped:
        return None

    if stripped.startswith("00"):
        stripped = "+" + stripped[2:]

    if LOCAL_IN_10_RE.match(stripped) and default_country_code:
        stripped = f"{default_country_code}{stripped}"
    elif match := LOCAL_IN_010_RE.match(stripped):
        if default_country_code:
            stripped = f"{default_country_code}{match.group(1)}"

    if not E164_PHONE_RE.match(stripped):
        raise ValueError("Enter a valid phone number in international format (e.g. +919876543210).")
    return stripped


def looks_like_phone(raw: Optional[str]) -> bool:
    if not isinstance(raw, str):
        return False
    s = raw.strip()
    if not s or "@" in s:
        return False
    return bool(PHONE_CANDIDATE_RE.match(s))
