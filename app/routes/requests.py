"""Ownership request flow: request, /requests inbox, approve and reject."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import RedirectResponse

from .. import db, forms, security, views
from ..repository import ownership as ownership_repo
from .datasets import detail_context, load_dataset, not_found_response

MAX_MESSAGE_LENGTH = 500


async def requests_page(request: Request):
    with db.transaction() as conn:
        user = security.require_user(request, conn)
        incoming = ownership_repo.incoming(conn, user)
        outgoing = ownership_repo.outgoing(conn, user["id"])
        return views.render(
            request,
            conn,
            "requests.html",
            {
                "active_nav": "requests",
                "incoming": incoming,
                "pending_incoming": [r for r in incoming if r["status"] == "pending"],
                "decided_incoming": [r for r in incoming if r["status"] != "pending"],
                "outgoing": outgoing,
            },
        )


async def create_request(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)

        if int(dataset["owner_id"]) == int(user["id"]):
            return RedirectResponse(
                f"/datasets/{dataset['slug']}?notice=you-own-this", status_code=303
            )

        message = forms.field(form, "message")[:MAX_MESSAGE_LENGTH]
        try:
            ownership_repo.create(
                conn, dataset_id=dataset["id"], requester_id=user["id"], message=message
            )
        except ownership_repo.DuplicateRequest:
            return views.render(
                request,
                conn,
                "dataset_detail.html",
                detail_context(
                    conn,
                    request,
                    dataset,
                    request_error="A request for this dataset is already pending — the owner has been notified in their Requests inbox.",
                ),
                status_code=400,
            )
        return RedirectResponse(
            f"/datasets/{dataset['slug']}?notice=request-sent", status_code=303
        )


def _load_request_for_decision(conn, request):
    request_row = ownership_repo.get(conn, int(request.path_params["request_id"]))
    if request_row is None:
        return None, None
    user = security.require_user(request, conn)
    dataset = {
        "owner_id": request_row["dataset_owner_id"],
        "slug": request_row["dataset_slug"],
    }
    security.require_owner_or_admin(user, dataset)
    if int(request_row["requester_id"]) == int(user["id"]):
        raise security.Forbidden("You cannot decide your own ownership request.")
    return request_row, user


async def approve(request: Request):
    await forms.read_form(request)  # CSRF-checked
    with db.transaction() as conn:
        request_row, user = _load_request_for_decision(conn, request)
        if request_row is None:
            return not_found_response(request, conn)
        if request_row["status"] != "pending":
            return RedirectResponse("/requests?notice=already-decided", status_code=303)
        ownership_repo.approve(conn, request_row, user["id"])
        return RedirectResponse("/requests?notice=approved", status_code=303)


async def reject(request: Request):
    await forms.read_form(request)
    with db.transaction() as conn:
        request_row, user = _load_request_for_decision(conn, request)
        if request_row is None:
            return not_found_response(request, conn)
        if request_row["status"] != "pending":
            return RedirectResponse("/requests?notice=already-decided", status_code=303)
        ownership_repo.reject(conn, request_row, user["id"])
        return RedirectResponse("/requests?notice=rejected", status_code=303)
