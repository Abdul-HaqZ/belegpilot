"""BelegPilot FastAPI application.

Run:  uvicorn app.main:app --reload --port 8000   (from backend/)
Docs: http://localhost:8000/docs
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy.orm import Session

from . import services
from .database import AuditLog, InvoiceRecord, SessionLocal, get_db, init_db
from .domain import FIELD_NAMES
from .export import export_json, export_xml_draft
from .privacy import pseudonymise_invoice
from .schemas import (
    AuditOut, FieldUpdate, InvoiceCreate, InvoiceOut, InvoiceSummary, SampleOut,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        if os.getenv("BELEGPILOT_SEED_SAMPLES", "1") == "1":
            services.seed_samples(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="BelegPilot API",
    description="German invoice extraction, validation, and human review. "
                "Demo data is synthetic; XML export is a draft, not "
                "certified XRechnung/ZUGFeRD.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_invoice(db: Session, invoice_id: int) -> InvoiceRecord:
    record = db.get(InvoiceRecord, invoice_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return record


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "belegpilot-backend"}


@app.get("/api/samples", response_model=list[SampleOut])
def samples():
    return services.list_samples()


@app.post("/api/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(payload: InvoiceCreate, db: Session = Depends(get_db)):
    record = services.create_invoice(
        db, payload.text, payload.source_name, synthetic=payload.synthetic)
    return services.record_to_dict(record)


@app.post("/api/invoices/upload", response_model=InvoiceOut, status_code=201)
async def upload_invoice(file: UploadFile = File(...),
                         db: Session = Depends(get_db)):
    raw = await file.read()
    if raw[:4] == b"%PDF":
        # PDF text extraction is a designed seam, not yet wired: add a
        # parser (e.g. Docling/pypdf) in app/extraction intake and feed
        # its text into services.create_invoice. Until then, be honest.
        raise HTTPException(
            status_code=415,
            detail="PDF intake is not wired in this MVP yet. Paste the "
                   "invoice text or upload a .txt file.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415,
                            detail="Only UTF-8 .txt uploads are supported.")
    if len(text.strip()) < 10:
        raise HTTPException(status_code=422, detail="Invoice text is too short.")
    record = services.create_invoice(db, text, file.filename or "upload.txt")
    return services.record_to_dict(record)


@app.get("/api/invoices", response_model=list[InvoiceSummary])
def list_invoices(status: str | None = None, db: Session = Depends(get_db)):
    query = db.query(InvoiceRecord).order_by(InvoiceRecord.id.desc())
    if status:
        query = query.filter(InvoiceRecord.status == status)
    return [services.record_summary(r) for r in query.all()]


@app.get("/api/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, privacy: bool = False,
                db: Session = Depends(get_db)):
    data = services.record_to_dict(_get_invoice(db, invoice_id))
    return pseudonymise_invoice(data) if privacy else data


@app.patch("/api/invoices/{invoice_id}/fields", response_model=InvoiceOut)
def correct_field(invoice_id: int, payload: FieldUpdate,
                  db: Session = Depends(get_db)):
    if payload.field not in FIELD_NAMES:
        raise HTTPException(status_code=422,
                            detail=f"Unknown field '{payload.field}'")
    record = services.correct_field(
        db, _get_invoice(db, invoice_id), payload.field, payload.value,
        actor=payload.actor)
    return services.record_to_dict(record)


@app.post("/api/invoices/{invoice_id}/approve", response_model=InvoiceOut)
def approve(invoice_id: int, db: Session = Depends(get_db)):
    record = services.approve_invoice(db, _get_invoice(db, invoice_id))
    return services.record_to_dict(record)


@app.get("/api/invoices/{invoice_id}/export.json")
def export_invoice_json(invoice_id: int, db: Session = Depends(get_db)):
    data = services.record_to_dict(_get_invoice(db, invoice_id))
    return JSONResponse(
        export_json(data),
        headers={"Content-Disposition":
                 f'attachment; filename="belegpilot-{invoice_id}.json"'})


@app.get("/api/invoices/{invoice_id}/export.xml")
def export_invoice_xml(invoice_id: int, db: Session = Depends(get_db)):
    data = services.record_to_dict(_get_invoice(db, invoice_id))
    return PlainTextResponse(
        export_xml_draft(data), media_type="application/xml",
        headers={"Content-Disposition":
                 f'attachment; filename="belegpilot-{invoice_id}-draft.xml"'})


@app.get("/api/audit", response_model=list[AuditOut])
def audit_log(invoice_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(AuditLog).order_by(AuditLog.id.desc())
    if invoice_id is not None:
        query = query.filter(AuditLog.invoice_id == invoice_id)
    return query.limit(200).all()
