"""Money helpers. Amounts are integer pence everywhere; Decimal for parsing, never float."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

# Unicode minus and en dash are read as "-".
_DASHES = str.maketrans({"−": "-", "–": "-"})
# A pound sign as written, or as it appears when the latin-1 file is mis-decoded.
_CURRENCY = r"Â£|£|�|GBP"
_AMOUNT = re.compile(
    rf"(?P<pre>(?:{_CURRENCY}|[-(\s])*)"  # currency sign, minus, "(", spaces
    r"(?P<int>[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)"  # 1,234,567 or 1234567
    r"(?:\.(?P<frac>[0-9]*))?"
    r"(?P<post>[)\-\s]*)",  # ")" and/or a trailing minus
    re.IGNORECASE,
)
MAX_DIGITS = 15  # pounds; anything longer is not a real amount


def parse_amount(text: str) -> int:
    """Parse a money string into integer pence.

    Accepts "£1,234.56", "-12.30", "(12.30)" and "12.30-" (negative), "1234", " 1,000 ", "GBP 5",
    and a mis-decoded pound sign ("�145.00", "Â£145.00"). Unicode minus and en dash count as "-".
    Raises ValueError on anything else, including other currencies, malformed thousands groups,
    more than two decimal places and double negatives.
    """
    if not isinstance(text, str):
        raise ValueError(f"amount must be text, got {type(text).__name__}")
    s = text.translate(_DASHES).strip()
    m = _AMOUNT.fullmatch(s)
    if not m:
        raise ValueError(f"not an amount: {text!r}")
    pre, whole, frac, post = m.group("pre"), m.group("int"), m.group("frac"), m.group("post")

    if len(re.findall(_CURRENCY, pre, re.IGNORECASE)) > 1:
        raise ValueError(f"not an amount: {text!r}")
    if pre.count("-") > 1 or pre.count("(") > 1 or post.count(")") > 1 or post.count("-") > 1:
        raise ValueError(f"not an amount: {text!r}")
    if ("(" in pre) != (")" in post):
        raise ValueError(f"unbalanced brackets in amount: {text!r}")
    negations = ("-" in pre) + ("(" in pre) + ("-" in post)
    if negations > 1:
        raise ValueError(f"double negative in amount: {text!r}")
    if frac is not None and not 1 <= len(frac) <= 2:
        raise ValueError(f"amount must have 1 or 2 decimal places: {text!r}")
    digits = whole.replace(",", "")
    if len(digits.lstrip("0")) > MAX_DIGITS:
        raise ValueError(f"amount too large: {text!r}")

    try:
        pence = int(Decimal(f"{digits}.{frac or '0'}").scaleb(2))
    except InvalidOperation as exc:  # pragma: no cover - the checks above guard this
        raise ValueError(f"not an amount: {text!r}") from exc
    return -pence if negations else pence


def fmt(pence: int) -> str:
    """Format integer pence as pounds: 123456 -> "£1,234.56", -1230 -> "-£12.30"."""
    sign = "-" if pence < 0 else ""
    pounds, rest = divmod(abs(int(pence)), 100)
    return f"{sign}£{pounds:,}.{rest:02d}"
