"""SQLAlchemy setup. SQLite by default, PostgreSQL-ready.

Set DATABASE_URL=postgresql+psycopg://... to move to Postgres; no code
changes needed. Schema is created with create_all for the MVP; Alembic
is the documented next step before any production data exists (see
README roadmap) — adding migrations before the schema stabilises would
be ceremony without benefit.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

def _default_database_url() -> str:
    # On Vercel only /tmp is writable and it is ephemeral per function
    # instance: demo state resets on cold starts/redeploys (by design for
    # the synthetic-data demo; set DATABASE_URL to a hosted Postgres for
    # anything persistent). Local/Docker behaviour is unchanged.
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/belegpilot.db"
    return "sqlite:///./belegpilot.db"


DATABASE_URL = os.getenv("DATABASE_URL") or _default_database_url()

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


class InvoiceRecord(Base):
    """One invoice document plus its extraction/validation state.

    fields/line_items/issues are JSON documents: their shape evolves with
    the extractor, and the review UI always loads the whole invoice.
    Trade-off documented in README; relational columns carry what we
    filter/sort by (status, synthetic, created_at).
    """

    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(255))
    raw_text: Mapped[str] = mapped_column(Text)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="needs_review", index=True)
    fields: Mapped[dict] = mapped_column(JSON, default=dict)
    line_items: Mapped[list] = mapped_column(JSON, default=list)
    issues: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now)

    audit_entries: Mapped[list["AuditLog"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan")


class AuditLog(Base):
    """Append-only record of human corrections and approvals."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))  # created|field_corrected|approved
    field: Mapped[str] = mapped_column(String(64), default="")
    old_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    actor: Mapped[str] = mapped_column(String(64), default="reviewer")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    invoice: Mapped[InvoiceRecord] = relationship(back_populates="audit_entries")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
