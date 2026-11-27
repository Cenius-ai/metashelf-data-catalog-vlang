"""Form parsing helper shared by every POST handler.

All mutating endpoints funnel through :func:`read_form`, which costs one
message parse and enforces the CSRF token, so no handler can forget either.
"""

from __future__ import annotations

from starlette.requests import Request

from . import security


def field(form: dict[str, list[str]], name: str, default: str = "") -> str:
    values = form.get(name) or []
    return values[0].strip() if values else default


def raw_field(form: dict[str, list[str]], name: str, default: str = "") -> str:
    values = form.get(name) or []
    return values[0] if values else default


def field_list(form: dict[str, list[str]], name: str) -> list[str]:
    return [value.strip() for value in (form.get(name) or []) if value.strip()]


def checkbox(form: dict[str, list[str]], name: str) -> bool:
    return field(form, name) in ("1", "on", "true", "yes")


async def read_form(request: Request, *, enforce_csrf: bool = True) -> dict[str, list[str]]:
    content_type = request.headers.get("content-type", "")
    if not (
        content_type.startswith("multipart/form-data")
        or content_type.startswith("application/x-www-form-urlencoded")
    ):
        return {}

    incoming = await request.form()
    form: dict[str, list[str]] = {}
    for key in incoming.keys():
        form[key] = [str(value) for value in incoming.getlist(key)]

    if enforce_csrf:
        security.validate_csrf(request, field(form, "_csrf"))
    return form
