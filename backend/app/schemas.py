"""Pydantic API schemas — the contract the Next.js frontend codes against."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class FieldValueOut(BaseModel):
    value: Any = None
    confidence: float = 0.0
    source: str = ""
    method: str = "missing"


class LineItemOut(BaseModel):
    description: str
    quantity: float
    unit_price: float
    line_total: float
    source: str = ""


class IssueOut(BaseModel):
    code: str
    severity: str
    field: str
    message: str


class InvoiceCreate(BaseModel):
    text: str = Field(min_length=10, description="Raw invoice text (paste or .txt content)")
    source_name: str = "pasted-text"
    synthetic: bool = False


class FieldUpdate(BaseModel):
    field: str
    value: Any
    actor: str = "reviewer"


class InvoiceSummary(BaseModel):
    id: int
    source_name: str
    synthetic: bool
    status: str
    supplier_name: Optional[str] = None
    invoice_number: Optional[str] = None
    gross_amount: Optional[float] = None
    issue_count: int = 0
    error_count: int = 0
    created_at: Optional[datetime] = None


class InvoiceOut(BaseModel):
    id: int
    source_name: str
    raw_text: str
    synthetic: bool
    status: str
    fields: dict[str, FieldValueOut]
    line_items: list[LineItemOut]
    issues: list[IssueOut]
    created_at: Optional[datetime] = None


class AuditOut(BaseModel):
    id: int
    invoice_id: int
    action: str
    field: str
    old_value: str
    new_value: str
    actor: str
    created_at: Optional[datetime] = None


class SampleOut(BaseModel):
    name: str
    text: str
    synthetic: bool = True
