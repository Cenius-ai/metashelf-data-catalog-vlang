"""Popularity leaderboard — shares app.ordering with the catalog Popular view."""

from __future__ import annotations

from starlette.requests import Request

from .. import db, ordering, views
from ..repository import datasets as datasets_repo


async def leaderboard_page(request: Request):
    with db.transaction() as conn:
        ranked = datasets_repo.leaderboard(conn)
        return views.render(
            request,
            conn,
            "leaderboard.html",
            {
                "active_nav": "leaderboard",
                "ranked": ranked,
                "top_query_count": ranked[0]["query_count"] if ranked else 0,
                "sort_label": ordering.SORT_POPULAR,
            },
        )
