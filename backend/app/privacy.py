"""Privacy helpers: PII pseudonymisation and masking.

Honest scope note: pseudonymisation is NOT anonymisation under GDPR —
pseudonymised data is still personal data. These helpers reduce exposure
(e.g. before sending text to an external model, or in logs/screenshots);
they do not make processing "GDPR-compliant" by themselves. The default
deployment is self-hosted and the deterministic extractor sends nothing
anywhere at all.
"""

from __future__ import annotations

import hashlib
import re

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"(?:\+49|0)[\s/-]?\d{2,5}[\s/-]?\d{3,}[\s/-]?\d*")


def mask_iban(iban: str | None) -> str | None:
    """DE89370400440532013000 -> DE89 **** **** **** **30 00 (last 4 kept)."""
    if not iban:
        return iban
    compact = re.sub(r"\s+", "", iban)
    if len(compact) <= 8:
        return "****"
    return f"{compact[:4]} **** **** **** **{compact[-4:-2]} {compact[-2:]}"


def _token(label: str, value: str) -> str:
    digest = hashlib.sha256(value.strip().lower().encode()).hexdigest()[:6]
    return f"[{label}-{digest}]"


def pseudonymise_text(text: str, names: list[str] | None = None) -> str:
    """Replace known names, emails, and phone numbers with stable tokens."""
    result = text or ""
    for name in names or []:
        if name and len(name) > 2:
            result = result.replace(name, _token("NAME", name))
    result = EMAIL_RE.sub(lambda m: _token("EMAIL", m.group(0)), result)
    result = PHONE_RE.sub("[PHONE]", result)
    return result


def pseudonymise_invoice(payload: dict) -> dict:
    """Return a copy of an invoice dict with PII fields pseudonymised."""
    import copy
    data = copy.deepcopy(payload)
    names = []
    for name in ("supplier_name", "customer_name"):
        fv = data.get("fields", {}).get(name)
        if fv and fv.get("value"):
            names.append(fv["value"])
            fv["value"] = _token(name.split("_")[0].upper(), fv["value"])
            fv["source"] = "[pseudonymised]"
    address = data.get("fields", {}).get("supplier_address")
    if address and address.get("value"):
        address["value"] = "[pseudonymised address]"
        address["source"] = "[pseudonymised]"
    iban = data.get("fields", {}).get("iban")
    if iban and iban.get("value"):
        iban["value"] = mask_iban(iban["value"])
        iban["source"] = "[pseudonymised]"
    if data.get("raw_text"):
        data["raw_text"] = pseudonymise_text(data["raw_text"], names)
    return data
