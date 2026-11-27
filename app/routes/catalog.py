"""Catalog listing: search, Popular/Recent toggle, tag and term filters."""

from __future__ import annotations

from starlette.requests import Request

from .. import db, ordering, security, views
from ..repository import datasets as datasets_repo
from ..repository import tags as tags_repo


async def catalog_page(request: Request):
    query = (request.query_params.get("q") or "").strip()[:120]
    sort = ordering.normalise_sort(request.query_params.get("sort"))
    tag = (request.query_params.get("tag") or "").strip()[:60] or None
    term = (request.query_params.get("term") or "").strip()[:80] or None

    with db.transaction() as conn:
        results = datasets_repo.list_datasets(conn, q=query, sort=sort, tag=tag, term=term)
        total_live = datasets_repo.count_all(conn)
        tag_options = tags_repo.list_all(conn)
        return views.render(
            request,
            conn,
            "catalog.html",
            {
                "active_nav": "catalog",
                "datasets": results,
                "result_count": len(results),
                "catalog_size": total_live,
                "query": query,
                "sort": sort,
                "active_tag": tag,
                "active_term": term,
                "tag_options": tag_options,
                "is_filtered": bool(query or tag or term),
            },
        )


async def home(request: Request):
    from starlette.responses import RedirectResponse

    with db.transaction() as conn:
        user = security.current_user(request, conn)
    return RedirectResponse("/dashboard" if user else "/catalog", status_code=303)
