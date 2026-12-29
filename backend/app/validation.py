"""Deterministic validation engine.

Extraction says "this is what the document claims"; validation says
"and here is whether those claims agree with each other". Arithmetic,
checksum, and date rules catch the errors that matter for payment:
wrong totals, wrong VAT, a mistyped IBAN. Every error — and every
low-confidence required field — routes the invoice to human review.
"""

from __future__ import annotations

from datetime import date

from .domain import (
    REQUIRED_FIELDS, REVIEW_CONFIDENCE_THRESHOLD, ExtractionResult,
    ValidationIssue,
)
from .parsing import iban_is_valid

CENT_TOLERANCE = 0.02
PLAUSIBLE_VAT_RATES = {0.0, 7.0, 19.0}  # German standard/reduced/zero


def validate(result: ExtractionResult) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    v = result.value

    for name in REQUIRED_FIELDS:
        fv = result.fields.get(name)
        if fv is None or fv.value in (None, ""):
            issues.append(ValidationIssue(
                "missing_field", "error", name,
                f"Required field '{name}' could not be extracted."))
        elif fv.confidence < REVIEW_CONFIDENCE_THRESHOLD:
            issues.append(ValidationIssue(
                "low_confidence", "warning", name,
                f"Field '{name}' has low extraction confidence "
                f"({fv.confidence:.2f}); please verify."))

    net, vat, gross = v("net_amount"), v("vat_amount"), v("gross_amount")
    rate, discount = v("vat_rate"), v("discount_amount") or 0.0

    if None not in (net, vat, gross) and abs(net + vat - gross) > CENT_TOLERANCE:
        issues.append(ValidationIssue(
            "gross_mismatch", "error", "gross_amount",
            f"Net ({net:.2f}) + VAT ({vat:.2f}) = {net + vat:.2f}, "
            f"but gross amount says {gross:.2f}."))

    if None not in (net, vat, rate):
        expected_vat = round(net * rate / 100, 2)
        if abs(expected_vat - vat) > CENT_TOLERANCE:
            issues.append(ValidationIssue(
                "vat_mismatch", "error", "vat_amount",
                f"VAT should be {rate:g}% of net {net:.2f} = "
                f"{expected_vat:.2f}, but document says {vat:.2f}."))

    if rate is not None and rate not in PLAUSIBLE_VAT_RATES:
        issues.append(ValidationIssue(
            "vat_rate_implausible", "warning", "vat_rate",
            f"VAT rate {rate:g}% is not a standard German rate (0/7/19)."))

    if result.line_items and net is not None:
        line_sum = round(sum(li.line_total for li in result.line_items), 2)
        expected_net = round(line_sum - discount, 2)
        if abs(expected_net - net) > CENT_TOLERANCE:
            issues.append(ValidationIssue(
                "line_sum_mismatch", "error", "net_amount",
                f"Line items sum to {line_sum:.2f} minus discount "
                f"{discount:.2f} = {expected_net:.2f}, but net amount "
                f"says {net:.2f}."))
        for li in result.line_items:
            if abs(round(li.quantity * li.unit_price, 2) - li.line_total) > CENT_TOLERANCE:
                issues.append(ValidationIssue(
                    "line_total_mismatch", "warning", "line_items",
                    f"Line '{li.description}': {li.quantity:g} x "
                    f"{li.unit_price:.2f} != {li.line_total:.2f}."))

    iban = v("iban")
    if iban and not iban_is_valid(iban):
        issues.append(ValidationIssue(
            "iban_invalid", "error", "iban",
            "IBAN fails the ISO 13616 mod-97 checksum or is not a "
            "22-character German IBAN. Do not pay to this account."))

    inv_date, due_date = v("invoice_date"), v("due_date")
    if inv_date and due_date:
        try:
            if date.fromisoformat(due_date) < date.fromisoformat(inv_date):
                issues.append(ValidationIssue(
                    "due_before_invoice", "error", "due_date",
                    "Due date is before the invoice date."))
        except ValueError:
            issues.append(ValidationIssue(
                "date_unparseable", "error", "invoice_date",
                "A date field is not in ISO format."))

    for name in ("net_amount", "vat_amount", "gross_amount"):
        amount = v(name)
        if amount is not None and amount < 0:
            issues.append(ValidationIssue(
                "negative_amount", "warning", name,
                f"Field '{name}' is negative; credit note (Gutschrift)?"))

    return issues


def status_for(issues: list[ValidationIssue]) -> str:
    """Any error or low-confidence warning means a human must look."""
    return "needs_review" if issues else "ready"
