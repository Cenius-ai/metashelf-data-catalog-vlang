"""Personal dashboard: my datasets, gained datasets, my requests, top-10 strip."""

from __future__ import annotations

from starlette.requests import Request

from .. import db, security, views
from ..repository import datasets as datasets_repo
from ..repository import ownership as ownership_repo


async def dashboard_page(request: Request):
    with db.transaction() as conn:
        user = security.require_user(request, conn)
        owned = datasets_repo.owned_by(conn, user["id"])
        gained = datasets_repo.gained_via_requests(conn, user["id"])
        gained_ids = {row["id"] for row in gained}
        own_only = [row for row in owned if row["id"] not in gained_ids]
        requests_out = ownership_repo.outgoing(conn, user["id"])
        incoming = ownership_repo.incoming(conn, user)
        pending_incoming = [row for row in incoming if row["status"] == "pending"]
        top_ten = datasets_repo.leaderboard(conn, limit=10)
        total_queries = sum(int(row["query_count"]) for row in owned)
        pending_out = [row for row in requests_out if row["status"] == "pending"]

        return views.render(
            request,
            conn,
            "dashboard.html",
            {
                "active_nav": "dashboard",
                "owned": own_only,
                "gained": gained,
                "all_owned": owned,
                "requests_out": requests_out,
                "pending_incoming": pending_incoming,
                "incoming_count": len(incoming),
                "pending_out_count": len(pending_out),
                "top_ten": top_ten,
                "total_queries": total_queries,
                "approved_out": [r for r in requests_out if r["status"] == "approved"],
            },
        )
