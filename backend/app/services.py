"""Business logic: intake -> extract -> validate -> review -> approve.

Kept out of the FastAPI routers so it is unit-testable without HTTP and
reusable from the evaluation harness.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from .database import AuditLog, InvoiceRecord
from .domain import ExtractionResult, FieldValue
from .extraction import Extractor, default_extractor
from .validation import status_for, validate

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLES_DIR = DATA_DIR / "samples"


def _apply_result(record: InvoiceRecord, result: ExtractionResult) -> None:
    issues = validate(result)
    record.fields = {k: v.to_dict() for k, v in result.fields.items()}
    record.line_items = [li.to_dict() for li in result.line_items]
    record.issues = [i.to_dict() for i in issues]
    if record.status != "approved":
        record.status = status_for(issues)


def create_invoice(db: Session, text: str, source_name: str,
                   synthetic: bool = False,
                   extractor: Extractor | None = None) -> InvoiceRecord:
    extractor = extractor or default_extractor()
    result = extractor.extract(text)
    record = InvoiceRecord(source_name=source_name, raw_text=text,
                           synthetic=synthetic)
    _apply_result(record, result)
    db.add(record)
    db.flush()
    db.add(AuditLog(invoice_id=record.id, action="created",
                    new_value=f"status={record.status}"))
    db.commit()
    db.refresh(record)
    return record


def correct_field(db: Session, record: InvoiceRecord, field_name: str,
                  value, actor: str = "reviewer") -> InvoiceRecord:
    """Human correction: update field, re-validate, audit the change."""
    fields = dict(record.fields or {})
    old = fields.get(field_name, {})
    fields[field_name] = FieldValue(
        value=value, confidence=1.0, source="human correction",
        method="human").to_dict()
    record.fields = fields
    # Rebuild an ExtractionResult so validation rules re-run on new values.
    from .domain import LineItem
    result = ExtractionResult(
        fields={k: FieldValue(**v) for k, v in fields.items()},
        line_items=[LineItem(**li) for li in (record.line_items or [])],
    )
    issues = validate(result)
    record.issues = [i.to_dict() for i in issues]
    if record.status == "approved":
        record.status = status_for(issues)  # editing reopens approval
    else:
        record.status = status_for(issues)
    db.add(AuditLog(
        invoice_id=record.id, action="field_corrected", field=field_name,
        old_value=json.dumps(old.get("value"), ensure_ascii=False),
        new_value=json.dumps(value, ensure_ascii=False), actor=actor))
    db.commit()
    db.refresh(record)
    return record


def approve_invoice(db: Session, record: InvoiceRecord,
                    actor: str = "reviewer") -> InvoiceRecord:
    record.status = "approved"
    db.add(AuditLog(invoice_id=record.id, action="approved", actor=actor,
                    new_value=f"open_issues={len(record.issues or [])}"))
    db.commit()
    db.refresh(record)
    return record


def list_samples() -> list[dict]:
    samples = []
    for path in sorted(SAMPLES_DIR.glob("sample-*.txt")):
        samples.append({"name": path.name,
                        "text": path.read_text(encoding="utf-8"),
                        "synthetic": True})
    return samples


def seed_samples(db: Session) -> int:
    """Load synthetic demo invoices once, so the review queue is alive."""
    if db.query(InvoiceRecord).count() > 0:
        return 0
    count = 0
    for sample in list_samples():
        create_invoice(db, sample["text"], sample["name"], synthetic=True)
        count += 1
    return count


def record_to_dict(record: InvoiceRecord) -> dict:
    return {
        "id": record.id,
        "source_name": record.source_name,
        "raw_text": record.raw_text,
        "synthetic": record.synthetic,
        "status": record.status,
        "fields": record.fields or {},
        "line_items": record.line_items or [],
        "issues": record.issues or [],
        "created_at": record.created_at,
    }


def record_summary(record: InvoiceRecord) -> dict:
    fields = record.fields or {}
    def val(name):
        return (fields.get(name) or {}).get("value")
    issues = record.issues or []
    return {
        "id": record.id,
        "source_name": record.source_name,
        "synthetic": record.synthetic,
        "status": record.status,
        "supplier_name": val("supplier_name"),
        "invoice_number": val("invoice_number"),
        "gross_amount": val("gross_amount"),
        "issue_count": len(issues),
        "error_count": sum(1 for i in issues if i.get("severity") == "error"),
        "created_at": record.created_at,
    }
