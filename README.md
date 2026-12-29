# BelegPilot — German invoice document AI with human review

**Turns messy German supplier invoices into validated structured data ready
for XRechnung/ZUGFeRD workflows, with a human review queue for
low-confidence fields.**

Built by **Abdul Haq Zulfiqar** (FAST-NUCES BS Software Engineering, 2026)
as a flagship portfolio project for Graduate/Junior Applied AI roles in
Germany. Positioning: *Applied AI for German business workflows — evaluated,
privacy-aware, human-approved.*

> **Honesty box.** All bundled invoices are **synthetic** (invented
> companies, fictional checksum-valid IBANs). The XML export is a **draft**
> and is **not certified XRechnung/ZUGFeRD / EN 16931**. Accuracy numbers
> below are measured on that synthetic set with the method stated — they
> are a regression gate, not a real-world claim. PDF intake is a designed
> seam, not yet wired (the API returns 415 and says so).

## Why this problem

Germany's e-invoicing mandate (receiving since 2025, issuing phasing in
2027/2028) forces every Mittelstand company to turn supplier invoices into
structured, validated data. The hard part is not "chat with a PDF" — it is
field-level extraction you can measure, arithmetic/checksum validation that
catches payment-blocking errors, and a review UX where a human corrects the
few uncertain fields in seconds. That is exactly what BelegPilot builds.

## Measured evaluation (real numbers, method stated)

Dataset: 16 synthetic German invoices, 4 layouts, 19%/7% VAT, discounts,
umlauts; 4 contain one planted error each. Gold labels in
`backend/data/gold.json`. Harness: `eval/run_eval.py` → `eval/REPORT.md`.

| Metric | Clean set | Noisy (OCR-style degraded) set |
|---|---|---|
| Field exact-match accuracy (12 fields) | **100.0%** | **92.7%** |
| Document exact-match rate | **100.0%** | **37.5%** |
| Line-item count accuracy | **100.0%** | **100.0%** |
| Mean extraction latency | **0.56 ms/document** | — |

Validation engine: **4/4 planted errors caught** (wrong gross, wrong VAT,
invalid IBAN checksum, line-sum mismatch), **0/12 clean documents** with a
false error.

One measured improvement: the noisy set first scored **82.3%** field
accuracy; failure analysis showed label variants (`MWST` without dot,
`Faelligkeitsdatum` spelling) were being missed. Accepting those variants
raised noisy accuracy to **92.7%**. Remaining noisy failures are mostly
umlaut transliteration in names/addresses (`Mueller` vs `Müller`) under
strict exact-match — documented in `eval/REPORT.md`, not hidden.

**Interpretation:** the clean layouts informed the parser, so clean numbers
are an upper bound. The next step is a held-out set of real, consented,
anonymised invoices. Until then, no production accuracy is claimed.

## Demo walkthrough (2 minutes)

1. Open the app — the review queue is seeded with 16 synthetic invoices;
   4 sit in *needs review* because validation caught a planted error.
2. Open one flagged invoice: the wrong gross total is highlighted with the
   arithmetic (`Net + VAT != Gross`), next to the source document.
3. Correct the field, save — validation re-runs, status flips to *ready*,
   and the correction appears in the audit log.
4. Toggle **Pseudonymise PII** — names, address, IBAN, and source text are
   masked. Export JSON or draft XML. Approve.

## Architecture

```
┌────────────────────────────┐        ┌──────────────────────────────────┐
│ Next.js + React + TS       │  /api  │ FastAPI (Python)                 │
│ Tailwind review-queue UI   │ ─────► │  ├─ extraction (deterministic-   │
│ app/ components/ lib/      │ rewrite│  │   first, optional Ollama LLM  │
└────────────────────────────┘  proxy │  │   behind Extractor interface) │
                                      │  ├─ validation engine            │
                                      │  ├─ privacy (pseudonymisation)   │
                                      │  ├─ export (JSON / draft XML)    │
                                      │  └─ services (review/audit)      │
                                      │ SQLAlchemy → SQLite (Postgres-   │
                                      │ ready via DATABASE_URL)          │
                                      └──────────────────────────────────┘
eval/run_eval.py ── gold set ──► field accuracy / catch rate / REPORT.md
```

- **Backend** (`backend/`): FastAPI + Pydantic schemas (typed contract),
  SQLAlchemy models (`invoices`, append-only `audit_log`), deterministic
  label-anchored extraction with per-field **confidence + source snippet**,
  validation rules, privacy helpers, exporters. 21 pytest tests.
- **Frontend** (`frontend/`): Next.js App Router, React, TypeScript,
  Tailwind. Typed API client mirrors the Pydantic schemas; `/api/*` is
  proxied to FastAPI via Next rewrites (same-origin, no CORS friction).
- **Eval** (`eval/`): labelled gold set + harness, run in CI as a
  regression gate alongside backend tests and frontend type-check/build.
- **Docker**: `docker-compose.yml` runs both services; SQLite in a named
  volume, PostgreSQL-ready via `DATABASE_URL`.

## Run it

Docker (both services):

```bash
docker compose up --build
# Frontend http://localhost:3000   Backend docs http://localhost:8000/docs
```

Local dev:

```bash
# Backend
cd backend
python3 -m venv ../.venv && ../.venv/bin/pip install -r requirements-dev.txt
../.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
npm install
npm run dev        # http://localhost:3000

# Tests + evaluation
cd backend && ../.venv/bin/python -m pytest tests -q
cd .. && .venv/bin/python eval/run_eval.py
```

Optional local LLM extraction: set `BELEGPILOT_OLLAMA_MODEL=qwen2.5`
(and `BELEGPILOT_OLLAMA_URL` if not `http://localhost:11434`). The LLM only
fills fields the deterministic pass missed or scored low; any failure falls
back to the deterministic result. Nothing leaves the machine by default.

## Design decisions and trade-offs

- **Deterministic-first, LLM-second.** German invoices are label-structured;
  regex+validation is free, offline, reproducible, and its failures are
  measurable per field. An LLM is a fallback for messy layouts behind the
  `Extractor` interface, never a single point of failure. Trade-off: truly
  free-form layouts need the LLM/document-AI path (roadmap).
- **Confidence + source snippet per field.** Traceability is the product:
  reviewers verify in seconds, and low confidence routes to humans instead
  of silently shipping wrong payment data.
- **Validation as a separate engine.** Extraction reports what the document
  claims; validation checks whether claims agree (net+VAT=gross, VAT math,
  line sums, IBAN mod-97, date logic). Planted-error catch rate is measured.
- **JSON columns for fields/line-items/issues** in SQLAlchemy, relational
  columns for what we filter by. The extraction shape evolves fast and the
  UI loads whole invoices; normalising now would add joins without benefit.
  Documented migration path: Alembic + normalised tables before production
  data. (Alembic is deliberately not added yet — migrations before schema
  stabilisation are ceremony.)
- **Next.js rewrite proxy** instead of browser→FastAPI CORS calls:
  same-origin in dev and Docker, one env var (`BACKEND_URL`) to repoint.
- **Draft XML, labelled draft.** Real XRechnung needs EN 16931 business-rule
  validation; claiming compliance without it would be false. The data model
  mirrors the shape so a real UBL/CII mapping is incremental.

## Trust pack (privacy & limits — not legal advice)

- **Data map:** invoice text + extracted fields + audit log, stored in the
  local database (SQLite volume / your Postgres). No third-party calls in
  the default configuration; optional Ollama is local.
- **Pseudonymisation toggle** masks names, address, IBAN, emails, phone in
  API responses/UI. Pseudonymisation is **not** anonymisation under GDPR.
- **Self-hosted by design:** `docker compose up` on your own infrastructure;
  no SaaS dependency, no external model API required.
- **Human approval:** nothing is auto-paid; flagged invoices require a
  reviewer, and every correction/approval is audit-logged.
- **Limits:** synthetic-data evaluation only; single VAT rate per invoice;
  text/.txt intake (PDF seam designed, not wired); German labels primary;
  not certified e-invoicing software; this section is engineering notes,
  not legal advice.

## Roadmap

1. PDF/image intake via a credited document parser (e.g. Docling) feeding
   the same extraction pipeline; OCR confidence into field confidence.
2. Held-out evaluation on real, consented, anonymised invoices; publish
   failure catalogue; German vs English label robustness.
3. Multi-rate VAT, credit notes (Gutschrift), recurring-supplier templates.
4. Real EN 16931 UBL export validated against the official validator —
   only then claim XRechnung readiness.
5. Alembic migrations, PostgreSQL deployment, auth/roles for reviewers,
   observability (per-document latency/cost traces).

## Interview talking points

- "Why not just send it to an LLM?" — cost, privacy, reproducibility, and
  measurability; deterministic where structure exists, LLM where it doesn't,
  validation over both. Show the 82.3% → 92.7% noisy-set improvement loop.
- "How do you know it works?" — gold set, per-field exact match, planted-
  error catch rate, false-positive count, failure examples in REPORT.md.
- "What breaks first in production?" — free-form layouts, multi-rate VAT,
  scanned-image OCR quality; each has a named mitigation in the roadmap.
- "GDPR?" — self-hosted default, pseudonymisation before any external call,
  honest pseudonymisation≠anonymisation, audit log, human approval.
- Likely questions to prepare: IBAN mod-97 walkthrough; confidence
  calibration; how review-queue rate trades off against automation rate;
  schema design for evolving extraction output; testing strategy
  (unit/API/eval-as-CI-gate).

## Honesty checklist

- [x] Synthetic data labelled in UI, API, exports, and this README
- [x] Draft XML labelled draft; no compliance claims
- [x] Metrics measured by `eval/run_eval.py`, method + dataset size stated
- [x] Failures published (noisy set), not cherry-picked away
- [x] Inspiration credited: Docling (local-first parsing), Presidio (PII
      layer), RAGFlow (ingestion quality) — studied, not copied; all code
      here is original
- [ ] Held-out real-invoice evaluation (roadmap, not yet done)
- [ ] PDF intake (seam designed, not wired)

## Project layout

```
backend/   FastAPI app (app/), pytest suite (tests/), synthetic data (data/)
frontend/  Next.js + React + TypeScript + Tailwind (app/, components/, lib/)
eval/      run_eval.py, results.json, REPORT.md
docker-compose.yml · .github/workflows/ci.yml
```

## Live demo (Vercel)

Single-project Vercel deployment (Next.js frontend + FastAPI as a
Python serverless function) is prepared and documented in
[`DEPLOY-VERCEL.md`](DEPLOY-VERCEL.md). The live demo serves
**synthetic sample data only**; state is ephemeral and resets on
cold starts/redeploys — do not enter real invoices.
