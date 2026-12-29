"""German number/date parsing and IBAN checksum.

These are the small, boring, testable building blocks the whole system
stands on. German invoices write 1.234,56 € (dot = thousands, comma =
decimal) and dates as 12.01.2026 or 12. Januar 2026.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

GERMAN_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8, "september": 9,
    "oktober": 10, "november": 11, "dezember": 12,
}

# A German money amount: 1.234,56 / 234,56 / 234 / -12,00, optional € / EUR.
MONEY_RE = re.compile(
    r"-?\d{1,3}(?:\.\d{3})*(?:,\d{2})|-?\d+(?:,\d{2})"
)


def parse_german_number(text: str) -> Optional[float]:
    """'1.234,56' -> 1234.56 ; '19' -> 19.0 ; '2,5' -> 2.5 ; junk -> None."""
    if text is None:
        return None
    cleaned = (
        str(text).strip()
        .replace("€", "").replace("EUR", "").replace("\u00a0", " ")
        .strip()
    )
    if not cleaned:
        return None
    # German format: dots group thousands, comma is the decimal separator.
    if "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        # No comma: a dot followed by exactly 3 digits is a thousands
        # separator (1.234 -> 1234); otherwise treat dot as decimal.
        if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", cleaned):
            cleaned = cleaned.replace(".", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def format_german_money(value: float) -> str:
    """1234.5 -> '1.234,50 €' (used by the sample generator and UI text)."""
    sign = "-" if value < 0 else ""
    whole, cents = divmod(round(abs(value) * 100), 100)
    grouped = f"{whole:,}".replace(",", ".")
    return f"{sign}{grouped},{cents:02d} €"


def find_money_amounts(line: str) -> list[float]:
    """All money-like numbers in a line, left to right."""
    amounts = []
    for match in MONEY_RE.finditer(line):
        value = parse_german_number(match.group(0))
        if value is not None:
            amounts.append(value)
    return amounts


def last_money_amount(line: str) -> Optional[float]:
    amounts = find_money_amounts(line)
    return amounts[-1] if amounts else None


_DATE_NUMERIC_RE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")
_DATE_WORD_RE = re.compile(
    r"(\d{1,2})\.\s*(" + "|".join(GERMAN_MONTHS) + r")\s+(\d{4})",
    re.IGNORECASE,
)


def parse_german_date(text: str) -> Optional[date]:
    """Parse the first German date in text: 12.01.2026 / 12. Januar 2026."""
    if not text:
        return None
    match = _DATE_NUMERIC_RE.search(text)
    if match:
        day, month, year = (int(g) for g in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None
    match = _DATE_WORD_RE.search(text)
    if match:
        day = int(match.group(1))
        month = GERMAN_MONTHS[match.group(2).lower()]
        year = int(match.group(3))
        try:
            return date(year, month, day)
        except ValueError:
            return None
    return None


IBAN_RE = re.compile(r"\bDE\d{2}(?:[ ]?\d{4}){4}[ ]?\d{2}\b")


def normalise_iban(text: str) -> str:
    return re.sub(r"\s+", "", text or "").upper()


def iban_is_valid(iban: str) -> bool:
    """ISO 13616 mod-97 checksum. German IBANs are exactly 22 chars."""
    compact = normalise_iban(iban)
    if not re.fullmatch(r"DE\d{20}", compact):
        return False
    # Move country + check digits to the end, letters -> numbers (A=10..Z=35).
    rearranged = compact[4:] + compact[:4]
    numeric = "".join(
        str(int(ch, 36)) if ch.isalpha() else ch for ch in rearranged
    )
    return int(numeric) % 97 == 1


def make_german_iban(bank_code: str, account: str) -> str:
    """Build a checksum-valid synthetic German IBAN (for demo data only)."""
    bank_code = bank_code.rjust(8, "0")[-8:]
    account = account.rjust(10, "0")[-10:]
    body = bank_code + account
    # DE -> 1314, check digits start as 00, then 98 - (n mod 97).
    check = 98 - (int(body + "131400") % 97)
    return f"DE{check:02d}{body}"


def group_iban(iban: str) -> str:
    compact = normalise_iban(iban)
    return " ".join(compact[i:i + 4] for i in range(0, len(compact), 4))
