"""Template environment and the single render helper used by every view."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.templating import Jinja2Templates

from . import models, security
from .repository import ownership as ownership_repo

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.filters["human_date"] = models.human_date
templates.env.filters["relative_time"] = models.relative_time
templates.env.filters["compact"] = models.compact_number
templates.env.filters["thousands"] = models.thousands
templates.env.filters["initial"] = models.initial
templates.env.filters["plural"] = models.plural
templates.env.globals["DATA_TYPES"] = models.DATA_TYPES


def render(
    request: Request,
    conn: sqlite3.Connection,
    template_name: str,
    context: dict | None = None,
    *,
    status_code: int = 200,
) -> HTMLResponse:
    """Render a page with the shared chrome context (nav badge, CSRF, user)."""
    user = security.current_user(request, conn)
    base: dict = {
        "current_user": user,
        "is_admin": security.is_admin(user),
        "nav_pending": ownership_repo.pending_incoming_count(conn, user),
        "csrf_token": security.csrf_token(request),
        "active_nav": "",
        "notice": request.query_params.get("notice", ""),
    }
    if context:
        base.update(context)
    return templates.TemplateResponse(request, template_name, base, status_code=status_code)
