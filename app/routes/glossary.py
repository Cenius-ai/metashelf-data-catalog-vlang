"""Glossary page, term creation and term attach/detach on datasets."""

from __future__ import annotations

import sqlite3

from starlette.requests import Request

from .. import db, forms, security, views
from ..repository import glossary as glossary_repo
from .datasets import detail_context, load_dataset, not_found_response

MAX_TERM_LENGTH = 60
MAX_DEFINITION_LENGTH = 600


def glossary_context(conn: sqlite3.Connection, **overrides) -> dict:
    context = {"active_nav": "glossary", "terms": glossary_repo.list_terms(conn), "values": {"term": "", "definition": ""}, "errors": {}}
    context.update(overrides)
    return context


async def glossary_page(request: Request):
    with db.transaction() as conn:
        return views.render(request, conn, "glossary.html", glossary_context(conn))


async def create(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        user = security.require_user(request, conn)
        term = forms.field(form, "term")
        definition = forms.field(form, "definition")
        values = {"term": term, "definition": definition}
        errors: dict[str, str] = {}

        if len(term) < 2:
            errors["term"] = "Enter the term you want to define."
        elif len(term) > MAX_TERM_LENGTH:
            errors["term"] = f"Keep terms under {MAX_TERM_LENGTH} characters."
        elif glossary_repo.get_by_name(conn, term) is not None:
            errors["term"] = "That term already exists."

        if len(definition) < 10:
            errors["definition"] = "Write a definition of at least 10 characters."
        elif len(definition) > MAX_DEFINITION_LENGTH:
            errors["definition"] = f"Keep definitions under {MAX_DEFINITION_LENGTH} characters."

        if errors:
            return views.render(
                request,
                conn,
                "glossary.html",
                glossary_context(conn, values=values, errors=errors),
                status_code=400,
            )

        glossary_repo.create(conn, term=term, definition=definition, created_by=user["id"])
        from starlette.responses import RedirectResponse

        return RedirectResponse("/glossary?notice=term-created", status_code=303)


async def attach_term(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)

        name = forms.field(form, "term")
        term = glossary_repo.get_by_name(conn, name) if name else None
        if term is None:
            return views.render(
                request,
                conn,
                "dataset_detail.html",
                detail_context(
                    conn,
                    request,
                    dataset,
                    term_error="Pick a term from the glossary — create missing terms on the Glossary page.",
                ),
                status_code=400,
            )
        glossary_repo.attach(conn, dataset["id"], term["id"])
        from starlette.responses import RedirectResponse

        return RedirectResponse(f"/datasets/{dataset['slug']}?notice=term-attached", status_code=303)


async def detach_term(request: Request):
    await forms.read_form(request)  # CSRF-checked
    from starlette.responses import RedirectResponse

    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)
        term_id = int(request.path_params["term_id"])
        if glossary_repo.get(conn, term_id) is None:
            return not_found_response(request, conn)
        glossary_repo.detach(conn, dataset["id"], term_id)
        return RedirectResponse(
            f"/datasets/{dataset['slug']}?notice=term-detached", status_code=303
        )
