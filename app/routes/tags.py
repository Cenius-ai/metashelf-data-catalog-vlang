"""Tag attach (existing or brand new) and detach on a dataset detail page."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import RedirectResponse

from .. import db, forms, security, views
from ..repository import tags as tags_repo
from .datasets import detail_context, load_dataset, not_found_response

MAX_TAG_NAME = 32


async def attach(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)

        new_tag = forms.field(form, "new_tag")
        error = ""
        tag_id: int | None = None

        if new_tag:
            if len(new_tag) > MAX_TAG_NAME:
                error = f"Keep tag names under {MAX_TAG_NAME} characters."
            else:
                tag_id = tags_repo.create(conn, new_tag.lower())
        else:
            raw_id = forms.field(form, "tag_id")
            try:
                tag_id = int(raw_id)
            except ValueError:
                error = "Pick a tag from the list or type a new one."
            if tag_id is not None and tags_repo.get(conn, tag_id) is None:
                error = "That tag no longer exists — pick another."
                tag_id = None

        if error:
            return views.render(
                request,
                conn,
                "dataset_detail.html",
                detail_context(conn, request, dataset, tag_error=error),
                status_code=400,
            )

        assert tag_id is not None
        tags_repo.attach(conn, dataset["id"], tag_id)
        return RedirectResponse(f"/datasets/{dataset['slug']}?notice=tag-added", status_code=303)


async def detach(request: Request):
    await forms.read_form(request)  # CSRF-checked
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)
        tag_id = int(request.path_params["tag_id"])
        if tags_repo.get(conn, tag_id) is None:
            return not_found_response(request, conn)
        tags_repo.detach(conn, dataset["id"], tag_id)
        return RedirectResponse(f"/datasets/{dataset['slug']}?notice=tag-removed", status_code=303)
