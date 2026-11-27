"""Dataset detail, create, edit, archive and unarchive."""

from __future__ import annotations

import sqlite3

from starlette.requests import Request
from starlette.responses import RedirectResponse

from .. import db, forms, security, views
from ..repository import columns as columns_repo
from ..repository import datasets as datasets_repo
from ..repository import glossary as glossary_repo
from ..repository import ownership as ownership_repo
from ..repository import query_events as query_events_repo
from ..repository import tags as tags_repo

MAX_NAME_LENGTH = 120
MAX_DESCRIPTION_LENGTH = 2000


def detail_context(
    conn: sqlite3.Connection,
    request: Request,
    dataset: dict,
    **overrides,
) -> dict:
    """Everything the detail page needs, including the inline form error slots."""
    user = security.current_user(request, conn)
    pending = None
    if user and int(dataset["owner_id"]) != int(user["id"]):
        pending = ownership_repo.pending_for(conn, dataset["id"], user["id"])

    can_edit = security.can_manage(user, dataset)
    read_only = bool(dataset["archived_at"])
    context = {
        "active_nav": "catalog",
        "dataset": dataset,
        "read_only": read_only,
        "can_edit": can_edit,
        "can_manage": can_edit and not read_only,
        "columns": columns_repo.list_for_dataset(conn, dataset["id"]),
        "last_query_at": query_events_repo.latest_for_dataset(conn, dataset["id"]),
        "ledger_rows": query_events_repo.count_for_dataset(conn, dataset["id"]),
        "dataset_tags": tags_repo.for_dataset(conn, dataset["id"]),
        "dataset_terms": glossary_repo.for_dataset(conn, dataset["id"]),
        "all_tags": tags_repo.list_all(conn),
        "all_terms": glossary_repo.list_terms(conn),
        "is_owner": bool(user) and int(dataset["owner_id"]) == int(user["id"]),
        "my_pending_request": pending,
        "open_request_count": len(
            [r for r in ownership_repo.incoming(conn, user) if r["status"] == "pending"]
        )
        if user
        else 0,
        "column_error": "",
        "column_values": {"name": "", "data_type": "string", "description": "", "nullable": True},
        "tag_error": "",
        "term_error": "",
        "request_error": "",
    }
    context.update(overrides)
    return context


def load_dataset(conn: sqlite3.Connection, slug: str) -> dict | None:
    return datasets_repo.get_by_slug(conn, slug)


def not_found_response(request: Request, conn: sqlite3.Connection):
    return views.render(
        request,
        conn,
        "404.html",
        {"active_nav": "", "missing_slug": request.path_params.get("slug", "")},
        status_code=404,
    )


async def detail_page(request: Request):
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        return views.render(request, conn, "dataset_detail.html", detail_context(conn, request, dataset))


# --------------------------------------------------------------------------- #
# Create
# --------------------------------------------------------------------------- #


def _form_context(
    conn: sqlite3.Connection,
    request: Request,
    *,
    dataset: dict | None,
    values: dict,
    errors: dict,
) -> dict:
    return {
        "active_nav": "catalog",
        "dataset": dataset,
        "values": values,
        "errors": errors,
        "all_tags": tags_repo.list_all(conn),
        "all_terms": glossary_repo.list_terms(conn),
        "can_manage": True,
    }


def _blank_values() -> dict:
    return {"name": "", "description": "", "tag_ids": set(), "term_ids": set()}


def _selected_ids(form: dict[str, list[str]], field_name: str) -> set[int]:
    selected: set[int] = set()
    for value in forms.field_list(form, field_name):
        try:
            selected.add(int(value))
        except ValueError:
            continue
    return selected


def _validate_dataset_form(form: dict[str, list[str]]) -> tuple[dict, dict]:
    name = forms.field(form, "name")
    description = forms.field(form, "description")
    errors: dict[str, str] = {}
    if len(name) < 2:
        errors["name"] = "Name is required — at least two characters."
    elif len(name) > MAX_NAME_LENGTH:
        errors["name"] = f"Keep the name under {MAX_NAME_LENGTH} characters."
    if len(description) < 10:
        errors["description"] = (
            "Add a short description (10+ characters) so consumers know what is inside."
        )
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        errors["description"] = f"Keep the description under {MAX_DESCRIPTION_LENGTH} characters."
    values = {
        "name": name,
        "description": description,
        "tag_ids": _selected_ids(form, "tag_id"),
        "term_ids": _selected_ids(form, "term_id"),
    }
    return values, errors


async def new_form(request: Request):
    with db.transaction() as conn:
        security.require_user(request, conn)
        return views.render(
            request,
            conn,
            "dataset_form.html",
            _form_context(conn, request, dataset=None, values=_blank_values(), errors={}),
        )


async def create(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        user = security.require_user(request, conn)
        values, errors = _validate_dataset_form(form)
        if errors:
            return views.render(
                request,
                conn,
                "dataset_form.html",
                _form_context(conn, request, dataset=None, values=values, errors=errors),
                status_code=400,
            )
        dataset_id = datasets_repo.create(
            conn,
            name=values["name"],
            description=values["description"],
            owner_id=user["id"],
        )
        tags_repo.replace_with_ids(conn, dataset_id, values["tag_ids"])
        for term_id in values["term_ids"]:
            if glossary_repo.get(conn, term_id) is not None:
                glossary_repo.attach(conn, dataset_id, term_id)

        created = datasets_repo.get_by_id(conn, dataset_id)
        return RedirectResponse(f"/datasets/{created['slug']}?notice=created", status_code=303)


# --------------------------------------------------------------------------- #
# Edit
# --------------------------------------------------------------------------- #


async def edit_form(request: Request):
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)
        values = {
            "name": dataset["name"],
            "description": dataset["description"],
            "tag_ids": {int(tag["id"]) for tag in dataset["tags"]},
            "term_ids": {int(term["id"]) for term in dataset["terms"]},
        }
        return views.render(
            request,
            conn,
            "dataset_form.html",
            _form_context(conn, request, dataset=dataset, values=values, errors={}),
        )


async def update(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)

        values, errors = _validate_dataset_form(form)
        if errors:
            return views.render(
                request,
                conn,
                "dataset_form.html",
                _form_context(conn, request, dataset=dataset, values=values, errors=errors),
                status_code=400,
            )

        datasets_repo.update(
            conn, dataset["id"], name=values["name"], description=values["description"]
        )
        tags_repo.replace_with_ids(conn, dataset["id"], values["tag_ids"])

        conn.execute(
            "DELETE FROM dataset_glossary_terms WHERE dataset_id = ?", (dataset["id"],)
        )
        for term_id in values["term_ids"]:
            if glossary_repo.get(conn, term_id) is not None:
                glossary_repo.attach(conn, dataset["id"], term_id)

        refreshed = datasets_repo.get_by_id(conn, dataset["id"])
        return RedirectResponse(
            f"/datasets/{refreshed['slug']}?notice=updated", status_code=303
        )


# --------------------------------------------------------------------------- #
# Archive lifecycle
# --------------------------------------------------------------------------- #


async def archive(request: Request):
    await forms.read_form(request)  # CSRF-checked
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)
        datasets_repo.set_archived(conn, dataset["id"], True)
        return RedirectResponse(f"/datasets/{dataset['slug']}?notice=archived", status_code=303)


async def unarchive(request: Request):
    await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)
        datasets_repo.set_archived(conn, dataset["id"], False)
        return RedirectResponse(f"/datasets/{dataset['slug']}?notice=restored", status_code=303)
