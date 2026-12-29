"""Domain model: extracted fields with confidence and source traceability.

Design decision: every extracted field is a FieldValue carrying the value,
a confidence score in [0, 1], and the exact source snippet it came from.
That traceability is the product — a reviewer can always ask "where did
this number come from?" and get an answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class FieldValue:
    value: Any = None
    confidence: float = 0.0
    source: str = ""
    method: str = "missing"  # label-regex | header | inferred | llm | human

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class LineItem:
    description: str
    quantity: float
    unit_price: float
    line_total: float
    source: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ValidationIssue:
    code: str
    severity: str  # error | warning
    field: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


FIELD_NAMES = [
    "supplier_name", "supplier_address", "customer_name", "invoice_number",
    "invoice_date", "due_date", "payment_terms", "iban", "discount_amount",
    "net_amount", "vat_rate", "vat_amount", "gross_amount",
]

REQUIRED_FIELDS = [
    "supplier_name", "invoice_number", "invoice_date", "net_amount",
    "vat_rate", "vat_amount", "gross_amount", "iban",
]

REVIEW_CONFIDENCE_THRESHOLD = 0.80


@dataclass
class ExtractionResult:
    fields: dict[str, FieldValue] = field(default_factory=dict)
    line_items: list[LineItem] = field(default_factory=list)

    def value(self, name: str) -> Any:
        fv = self.fields.get(name)
        return fv.value if fv else None
