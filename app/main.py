"""Metashelf Data Catalog — Starlette application entrypoint.

Run with:  python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import PlainTextResponse, RedirectResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import config, db, security, seed, views
from .middleware import SecurityHeadersMiddleware
from .routes import api, auth, catalog, columns, dashboard, datasets, glossary, leaderboard
from .routes import requests as requests_routes
from .routes import tags

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("metashelf")

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app):
    db.init_schema()
    if seed.ensure_seed():
        logger.info("demo catalog seeded")
    logger.info("metashelf ready — sqlite at %s", config.database_path())
    yield


# --------------------------------------------------------------------------- #
# Exception handlers
# --------------------------------------------------------------------------- #


async def handle_login_required(request, exc: security.LoginRequired):
    return RedirectResponse(f"/login?next={exc.next_path}", status_code=303)


async def handle_forbidden(request, exc: security.Forbidden):
    with db.transaction() as conn:
        return views.render(
            request,
            conn,
            "403.html",
            {"active_nav": "", "detail": exc.detail},
            status_code=403,
        )


async def handle_csrf(request, exc: security.CsrfError):
    with db.transaction() as conn:
        return views.render(
            request,
            conn,
            "403.html",
            {
                "active_nav": "",
                "detail": "Your form token expired. Reload the page and try again.",
            },
            status_code=403,
        )


async def handle_http_exception(request, exc: HTTPException):
    if exc.status_code == 404:
        with db.transaction() as conn:
            return views.render(
                request,
                conn,
                "404.html",
                {"active_nav": "", "missing_slug": request.url.path},
                status_code=404,
            )
    return PlainTextResponse(exc.detail or "Error", status_code=exc.status_code)


async def handle_unexpected(request, exc: Exception):
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    try:
        with db.transaction() as conn:
            return views.render(request, conn, "500.html", {"active_nav": ""}, status_code=500)
    except Exception:  # never mask the original failure with a render error
        logger.exception("failed to render the 500 page")
        return PlainTextResponse("Internal Server Error", status_code=500)


async def health(request):
    return PlainTextResponse("ok")


async def forbidden_page(request):
    """Public page explaining the owner-or-admin rule (linked from 403 responses)."""
    with db.transaction() as conn:
        return views.render(
            request,
            conn,
            "403.html",
            {"active_nav": "", "detail": ""},
            status_code=403,
        )


routes = [
    Route("/", catalog.home, methods=["GET"]),
    Route("/health", health, methods=["GET"]),
    Route("/403", forbidden_page, methods=["GET"]),
    # auth
    Route("/login", auth.login_page, methods=["GET"]),
    Route("/login", auth.login_submit, methods=["POST"]),
    Route("/signup", auth.signup_page, methods=["GET"]),
    Route("/signup", auth.signup_submit, methods=["POST"]),
    Route("/logout", auth.logout, methods=["POST"]),
    # signed-in surfaces
    Route("/dashboard", dashboard.dashboard_page, methods=["GET"]),
    Route("/requests", requests_routes.requests_page, methods=["GET"]),
    Route("/requests/{request_id:int}/approve", requests_routes.approve, methods=["POST"]),
    Route("/requests/{request_id:int}/reject", requests_routes.reject, methods=["POST"]),
    # public catalog surfaces
    Route("/catalog", catalog.catalog_page, methods=["GET"]),
    Route("/leaderboard", leaderboard.leaderboard_page, methods=["GET"]),
    Route("/glossary", glossary.glossary_page, methods=["GET"]),
    Route("/glossary", glossary.create, methods=["POST"]),
    # JSON API (session-cookie authenticated)
    Route("/api/datasets", api.datasets_api, methods=["GET"]),
    # datasets
    Route("/datasets/new", datasets.new_form, methods=["GET"]),
    Route("/datasets", datasets.create, methods=["POST"]),
    Route("/datasets/{slug}", datasets.detail_page, methods=["GET"]),
    Route("/datasets/{slug}/edit", datasets.edit_form, methods=["GET"]),
    Route("/datasets/{slug}/edit", datasets.update, methods=["POST"]),
    Route("/datasets/{slug}/archive", datasets.archive, methods=["POST"]),
    Route("/datasets/{slug}/unarchive", datasets.unarchive, methods=["POST"]),
    Route("/datasets/{slug}/columns", columns.create, methods=["POST"]),
    Route(
        "/datasets/{slug}/columns/{column_id:int}/delete", columns.delete, methods=["POST"]
    ),
    Route("/datasets/{slug}/tags", tags.attach, methods=["POST"]),
    Route("/datasets/{slug}/tags/{tag_id:int}/delete", tags.detach, methods=["POST"]),
    Route("/datasets/{slug}/terms", glossary.attach_term, methods=["POST"]),
    Route(
        "/datasets/{slug}/terms/{term_id:int}/delete", glossary.detach_term, methods=["POST"]
    ),
    Route("/datasets/{slug}/requests", requests_routes.create_request, methods=["POST"]),
    # static assets
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

middleware = [
    Middleware(SecurityHeadersMiddleware),
    Middleware(
        SessionMiddleware,
        secret_key=config.secret_key(),
        session_cookie=config.SESSION_COOKIE,
        max_age=config.SESSION_MAX_AGE,
        same_site="lax",
        https_only=False,
    ),
]

exception_handlers = {
    security.LoginRequired: handle_login_required,
    security.Forbidden: handle_forbidden,
    security.CsrfError: handle_csrf,
    HTTPException: handle_http_exception,
    Exception: handle_unexpected,
}

app = Starlette(
    debug=False,
    routes=routes,
    middleware=middleware,
    exception_handlers=exception_handlers,
    lifespan=lifespan,
)


if __name__ == "__main__":  # pragma: no cover - convenience entrypoint
    import uvicorn

    logger.info("listening on %s:%s", config.host(), config.port())
    uvicorn.run("app.main:app", host=config.host(), port=config.port(), log_level="info")
