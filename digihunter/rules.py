"""Rules of the Digikala "Shakar-e Ganj" (treasure hunt) code.

From the official FAQ of the prize-catcher page:

* The treasure code is 5 or 6 characters long.
* It starts with the two letters "DK".
* It contains ONLY English letters.  If the string contains symbols such as
  '#', '%', '&' (or '+', '?', ...) it is NOT the correct code.
* The FAQ for code entry also mentions digits ("حروف و عددها"), so a relaxed
  mode that allows digits is available behind a flag.  The strict rule
  (letters only) is the default.

This module is pure logic so it can be unit-tested without network access.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Strict rule: DK + 3 or 4 English letters, nothing else.
STRICT_CODE_RE = re.compile(r"\bDK[A-Za-z]{3,4}\b", re.IGNORECASE)

# Relaxed rule: DK + 3 or 4 letters/digits (used only with --relaxed).
RELAXED_CODE_RE = re.compile(r"\bDK[A-Za-z0-9]{3,4}\b", re.IGNORECASE)

# Anything that *looks* like it wanted to be a code: starts with DK and is
# surrounded by non-alphanumerics, but may contain symbols or a wrong length.
NEAR_MISS_RE = re.compile(r"(?<![A-Za-z0-9])DK[A-Za-z0-9#%&+?*/\\,._\-]{2,10}(?![A-Za-z0-9])")

# Symbols that, per the FAQ, immediately disqualify a candidate.
FORBIDDEN_SYMBOLS = set('#%&+?*/\\,;:!?()[]{}<>|`~@$^=')


@dataclass
class Finding:
    """One candidate code discovered in an image."""

    code: str                      # normalized (upper-case) candidate, e.g. "DKABCD"
    source: str                    # "ocr" or "vision"
    product_id: int | str | None = None
    product_title: str = ""
    image_url: str = ""
    image_path: str = ""
    raw: str = ""                  # the raw token as it was found
    confidence: float = 0.5        # heuristic 0..1, used for ranking
    near_miss: bool = False        # True when it looked like a code but broke a rule
    reason: str = field(default="")  # why it is a near-miss


def normalize(raw: str) -> str:
    return raw.strip().upper()


def is_valid_code(raw: str, relaxed: bool = False) -> bool:
    """True when `raw` is exactly a valid treasure code."""
    s = normalize(raw)
    if not s.startswith("DK"):
        return False
    if len(s) not in (5, 6):
        return False
    body = s[2:]
    if relaxed:
        return bool(re.fullmatch(r"[A-Z0-9]{3,4}", body))
    return bool(re.fullmatch(r"[A-Z]{3,4}", body))


def _classify_near_miss(raw: str, relaxed: bool) -> str:
    """Return a human-readable reason why `raw` is not a valid code."""
    s = normalize(raw)
    bad_symbols = sorted({c for c in s if c in FORBIDDEN_SYMBOLS})
    if bad_symbols:
        return f"contains forbidden symbols: {''.join(bad_symbols)}"
    if not s.startswith("DK"):
        return "does not start with DK"
    body = s[2:]
    if len(s) < 5:
        return "too short (needs 5 or 6 characters)"
    if len(s) > 6:
        return "too long (needs 5 or 6 characters)"
    if not relaxed and re.search(r"[0-9]", body):
        return "contains digits (strict rule is letters only)"
    return "invalid characters"


def find_codes(text: str, relaxed: bool = False) -> list[str]:
    """Extract valid treasure codes from free text (OCR output)."""
    pattern = RELAXED_CODE_RE if relaxed else STRICT_CODE_RE
    out: list[str] = []
    for m in pattern.finditer(text or ""):
        code = normalize(m.group(0))
        if is_valid_code(code, relaxed=relaxed) and code not in out:
            out.append(code)
    return out


def find_near_misses(text: str, relaxed: bool = False) -> list[tuple[str, str]]:
    """Extract DK-shaped strings that are NOT valid codes, with the reason.

    These are useful to send to a vision model for a second opinion, because
    OCR often corrupts exactly the interesting strings.
    """
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for m in NEAR_MISS_RE.finditer(text or ""):
        raw = m.group(0)
        key = normalize(raw)
        if key in seen:
            continue
        if is_valid_code(key, relaxed=relaxed):
            continue
        seen.add(key)
        out.append((key, _classify_near_miss(key, relaxed=relaxed)))
    return out


def scan_text(text: str, relaxed: bool = False) -> tuple[list[str], list[tuple[str, str]]]:
    """Convenience wrapper: (valid_codes, near_misses) from one text blob."""
    return find_codes(text, relaxed=relaxed), find_near_misses(text, relaxed=relaxed)
