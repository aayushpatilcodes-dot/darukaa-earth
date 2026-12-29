"""Vercel entry point: serves the FastAPI backend from the same domain as the frontend."""

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402
from app.migrate import upgrade_to_head  # noqa: E402

# Runs once per new server instance; a no-op when the schema is already current.
upgrade_to_head(BACKEND)

__all__ = ["app"]
