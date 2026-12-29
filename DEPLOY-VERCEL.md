# BelegPilot — free live demo on Vercel (single project)

> **Demo mode.** The deployed app serves **synthetic sample data only**
> (16 synthetic invoices). State lives in ephemeral serverless storage and
> **resets on cold starts and redeploys**. Do not enter real invoices.
> The UI carries the same banner. This is a portfolio demo, not a
> production deployment.

## Architecture chosen (and why)

One Vercel project per app, **Root Directory = repository root** (not
`frontend/`), because the Python function needs `backend/` in the same
deployment. No repo restructuring; local dev and Docker Compose are
unchanged.

```
Browser ──► Vercel project (repo root)
              ├─ /            Next.js frontend (built from frontend/)
              └─ /api/*  ──►  api/index.py  (Python serverless function)
                                 └─ imports backend/app/main.py (FastAPI ASGI app)
                                 └─ SQLite at /tmp/belegpilot.db (ephemeral, seeded)
```

- Root `vercel.json` builds the frontend from the subdir
  (`installCommand`/`buildCommand` cd into `frontend/`,
  `outputDirectory: frontend/.next`, framework preset `nextjs`) and
  rewrites `/api/:path*` → `/api/index.py`.
- `api/index.py` is a thin shim: it puts `backend/` on `sys.path` and
  re-exports the existing FastAPI `app`. Vercel's Python runtime serves
  ASGI apps directly — no Mangum/adapter needed.
- `functions.api/index.py.includeFiles: backend/**` guarantees the
  synthetic sample data under `backend/data/` is bundled with the
  function (import tracing alone would miss data files).
- Root `requirements.txt` just redirects (`-r backend/requirements.txt`)
  so Vercel installs Python deps from the project root while
  `backend/requirements.txt` stays the single source of truth.
  `.python-version` pins Python 3.12 (matches local/Docker).
- `frontend/next.config.mjs`: the `/api/*` → `BACKEND_URL` Next.js
  rewrite proxy is **disabled when `VERCEL` is set** (it would point at
  localhost); Vercel's own rewrite routes `/api/*` to the function,
  same-origin, so no CORS/`BACKEND_URL` is needed in production.
  Local/Docker behaviour is identical to before.
- `backend/app/database.py`: with no `DATABASE_URL` and `VERCEL` set,
  SQLite defaults to `sqlite:////tmp/belegpilot.db` (only `/tmp` is writable
  in a function). Local/Docker defaults are unchanged.
- Seeding: `BELEGPILOT_SEED_SAMPLES` already defaults to `1` in `backend/app/main.py` (and `api/index.py` setdefaults it), so a cold start re-seeds the
  synthetic samples (seed is a no-op when the DB is non-empty).

Rejected alternative: two Vercel projects (frontend with Root
Directory `frontend/` + separate Python project) — more moving parts,
cross-origin API URL/CORS to manage, and `backend/` would sit outside
the frontend project's root. The single-project layout keeps the
existing same-origin `/api/*` contract the frontend already uses.

## Exact Vercel settings

Create/import the project from this repo (after pushing — not done here):

| Setting | Value |
|---|---|
| Root Directory | `./` (repository root — **not** `frontend/`) |
| Framework Preset | Next.js (also pinned in `vercel.json`) |
| Install Command | `cd frontend && npm ci` (from `vercel.json`; leave dashboard override off) |
| Build Command | `cd frontend && npm run build` (from `vercel.json`) |
| Output Directory | `frontend/.next` (from `vercel.json`) |
| Node / Python | Vercel defaults; Python pinned to 3.12 via `.python-version` |

Expected URL pattern: `https://belegpilot-<scope>.vercel.app` (project name
+ account scope; a custom domain can be attached later). API health
check: `https://<deployment>/api/health`.

## Environment variables (names only — no secrets needed for the demo)

| Name | Recommended demo value | Notes |
|---|---|---|
| `BELEGPILOT_SEED_SAMPLES` | `1` | Seed synthetic samples on cold start. Also the code default on Vercel; set it explicitly so intent is visible in the dashboard. |
| `DATABASE_URL` | *(leave unset)* | Unset ⇒ ephemeral `/tmp` SQLite. Only set this to a hosted Postgres URL (a secret — dashboard only, never in code) if persistence is ever wanted; that also requires adding a Postgres driver (e.g. `psycopg`) to `backend/requirements.txt`. |
| `BACKEND_URL` | *(do not set on Vercel)* | Local/Docker only; ignored on Vercel by design. |
| `FRONTEND_ORIGIN` | *(leave unset)* | Same-origin on Vercel, so CORS is not exercised. |
| `BELEGPILOT_OLLAMA_URL / BELEGPILOT_OLLAMA_MODEL` | *(leave unset)* | Optional local-LLM seam; no Ollama exists in a Vercel function, and the deterministic pipeline is the evaluated path. |

## Caveats

- **Cold starts:** first `/api/*` hit after idle boots Python + FastAPI
  and re-seeds (16 synthetic invoices); expect a few seconds, then warm requests
  are fast. `maxDuration: 60` is set for the function.
- **State resets / divergence:** each function instance has its own
  `/tmp` SQLite. Edits/approvals survive only while that instance stays
  warm; concurrent instances can briefly show different state, and a
  redeploy wipes everything back to the seeded samples. Intended for a
  synthetic demo; unacceptable for real data.
- **No auth:** anyone with the URL can use the demo (including creating
  invoices and approving). Acceptable only because data is synthetic
  and ephemeral — do not point real users/data at it.
- Upload/request limits of the platform apply (BelegPilot `.txt` upload
  is small; PDF intake is still the documented 415 seam).

## What changed in code for this

New: `vercel.json`, `api/index.py`, root `requirements.txt`,
`.python-version`, `.vercelignore`, this file.
Edited: `frontend/next.config.mjs` (proxy off on Vercel),
`backend/app/database.py` (`/tmp` SQLite default on Vercel),
`frontend/components/ReviewApp.tsx` (visible live-demo banner),
README (demo/deploy pointer).
Dockerfiles and `docker-compose.yml` untouched.

## Verified locally (before any deploy)

- Backend pytest suite passes unchanged.
- Serverless entrypoint simulated with `VERCEL=1`, no `DATABASE_URL`,
  no seed env: `api/index.py` imports, `/api/health` OK, seeded queue
  and `/api/samples` return 200 via FastAPI `TestClient`.
- Frontend `npm run typecheck` and `VERCEL=1 npm run build` pass.
- Not yet verified: an actual Vercel build/deploy (needs push + import).
  First-deploy smoke test: open `/`, confirm the banner + seeded queue,
  hit `/api/health`, make one edit, redeploy/cold-start and confirm the
  reset-to-samples behaviour.
