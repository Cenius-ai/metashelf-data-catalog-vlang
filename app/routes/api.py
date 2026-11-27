"""JSON API: catalog data for session-authenticated clients.

Returns 401 JSON (never an HTML redirect) when the request carries no valid
session, so an API client can tell "not signed in" from "not found".
"""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import db, ordering, security
from ..repository import datasets as datasets_repo

MAX_QUERY_LENGTH = 120


def serialise_dataset(dataset: dict) -> dict:
    return {
        "id": int(dataset["id"]),
        "slug": dataset["slug"],
        "name": dataset["name"],
        "description": dataset["description"],
        "owner": {"name": dataset["owner_name"], "email": dataset["owner_email"]},
        "query_count": int(dataset["query_count"]),
        "column_count": int(dataset["column_count"]),
        "archived": dataset["archived_at"] is not None,
        "archived_at": dataset["archived_at"],
        "tags": [tag["name"] for tag in dataset["tags"]],
        "terms": [term["term"] for term in dataset["terms"]],
        "created_at": dataset["created_at"],
        "updated_at": dataset["updated_at"],
        "url": f"/datasets/{dataset['slug']}",
    }


async def datasets_api(request: Request) -> JSONResponse:
    query = (request.query_params.get("q") or "").strip()[:MAX_QUERY_LENGTH]
    sort = ordering.normalise_sort(request.query_params.get("sort"))
    tag = (request.query_params.get("tag") or "").strip()[:60] or None
    term = (request.query_params.get("term") or "").strip()[:80] or None

    with db.transaction() as conn:
        user = security.current_user(request, conn)
        if user is None:
            return JSONResponse(
                {"error": "authentication required", "login": "/login"},
                status_code=401,
                headers={"WWW-Authenticate": "Cookie"},
            )
        rows = datasets_repo.list_datasets(conn, q=query, sort=sort, tag=tag, term=term)
        return JSONResponse(
            {
                "count": len(rows),
                "sort": sort,
                "query": query,
                "tag": tag,
                "term": term,
                "requested_by": user["email"],
                "datasets": [serialise_dataset(row) for row in rows],
            }
        )
