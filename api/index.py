"""BelegPilot Vercel serverless entrypoint.

Vercel's Python runtime serves the module-level ASGI ``app`` below.
The FastAPI application itself stays in ``backend/app/main.py`` so the
local/Docker layout is unchanged; this shim only puts ``backend/`` on
``sys.path``. Requests arrive here via the ``/api/:path*`` rewrite in
the root ``vercel.json`` (same-origin with the Next.js frontend, so no
CORS or BACKEND_URL is needed on Vercel).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Demo defaults on Vercel (explicit env vars in the Vercel dashboard win):
# seed the synthetic samples so the review queue is alive on cold start.
# DATABASE_URL is defaulted to ephemeral /tmp SQLite in
# backend/app/database.py when VERCEL is set.
os.environ.setdefault("BELEGPILOT_SEED_SAMPLES", "1")

_BACKEND = Path(__file__).resolve().parent.parent / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

from app.main import app  # noqa: E402,F401  (ASGI app served by Vercel)
