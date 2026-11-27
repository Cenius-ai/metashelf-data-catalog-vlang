"""Schema column add/delete with duplicate-name validation."""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import RedirectResponse

from .. import db, forms, models, security, views
from ..repository import columns as columns_repo
from .datasets import detail_context, load_dataset, not_found_response

MAX_COLUMN_NAME = 64


async def create(request: Request):
    form = await forms.read_form(request)
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)

        name = forms.field(form, "name")
        data_type = forms.field(form, "data_type", "string")
        description = forms.field(form, "description")
        nullable = forms.checkbox(form, "nullable")

        values = {
            "name": name,
            "data_type": data_type,
            "description": description,
            "nullable": nullable,
        }
        error = ""
        if not name:
            error = "Column name is required."
        elif len(name) > MAX_COLUMN_NAME:
            error = f"Keep column names under {MAX_COLUMN_NAME} characters."
        elif data_type not in models.DATA_TYPES:
            error = "Pick one of the supported column types."
        elif columns_repo.name_taken(conn, dataset["id"], name):
            error = f'"{name}" already exists on this dataset — column names must be unique.'

        if error:
            return views.render(
                request,
                conn,
                "dataset_detail.html",
                detail_context(
                    conn, request, dataset, column_error=error, column_values=values
                ),
                status_code=400,
            )

        columns_repo.add(
            conn,
            dataset_id=dataset["id"],
            name=name,
            data_type=data_type,
            nullable=nullable,
            description=description,
        )
        return RedirectResponse(
            f"/datasets/{dataset['slug']}?notice=column-added#schema", status_code=303
        )


async def delete(request: Request):
    await forms.read_form(request)  # CSRF-checked
    with db.transaction() as conn:
        dataset = load_dataset(conn, request.path_params["slug"])
        if dataset is None:
            return not_found_response(request, conn)
        user = security.require_user(request, conn)
        security.require_owner_or_admin(user, dataset)

        column = columns_repo.get(conn, int(request.path_params["column_id"]))
        if column is None or int(column["dataset_id"]) != int(dataset["id"]):
            return not_found_response(request, conn)

        columns_repo.delete(conn, column["id"], dataset["id"])
        return RedirectResponse(
            f"/datasets/{dataset['slug']}?notice=column-removed#schema", status_code=303
        )
