"""Sign-in, sign-up and sign-out."""

from __future__ import annotations

import re

from starlette.requests import Request
from starlette.responses import RedirectResponse

from .. import db, forms, security, views
from ..repository import users as users_repo

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def _login_context(**overrides) -> dict:
    context = {"email": "", "next_target": "/dashboard", "form_error": "", "errors": {}}
    context.update(overrides)
    return context


async def login_page(request: Request):
    with db.transaction() as conn:
        if security.current_user(request, conn) is not None:
            return RedirectResponse("/dashboard", status_code=303)
        return views.render(
            request,
            conn,
            "login.html",
            _login_context(next_target=security.redirect_target(request.query_params.get("next"))),
        )


async def login_submit(request: Request):
    form = await forms.read_form(request, enforce_csrf=False)
    email = forms.field(form, "email")
    password = forms.raw_field(form, "password")
    next_target = security.redirect_target(forms.field(form, "next"))

    errors: dict[str, str] = {}
    if not email:
        errors["email"] = "Enter the e-mail address for your account."
    if not password:
        errors["password"] = "Enter your password."

    throttle_key = f"{(request.client.host if request.client else 'local')}:{email.lower()}"

    if errors:
        with db.transaction() as conn:
            return views.render(
                request,
                conn,
                "login.html",
                _login_context(email=email, next_target=next_target, errors=errors),
                status_code=400,
            )

    if not security.login_attempts_allowed(throttle_key):
        with db.transaction() as conn:
            return views.render(
                request,
                conn,
                "login.html",
                _login_context(
                    email=email,
                    next_target=next_target,
                    form_error="Too many sign-in attempts. Wait a minute and try again.",
                ),
                status_code=429,
            )

    with db.transaction() as conn:
        user = users_repo.find_for_login(conn, email)
        if user is None or not security.verify_password(password, user["password_hash"]):
            security.record_login_failure(throttle_key)
            return views.render(
                request,
                conn,
                "login.html",
                _login_context(
                    email=email,
                    next_target=next_target,
                    form_error="Email or password is incorrect.",
                ),
                status_code=401,
            )
        security.clear_login_failures(throttle_key)
        security.sign_in(request, conn, user)
        return RedirectResponse(next_target, status_code=303)


async def signup_page(request: Request):
    with db.transaction() as conn:
        if security.current_user(request, conn) is not None:
            return RedirectResponse("/dashboard", status_code=303)
        return views.render(
            request, conn, "signup.html", {"display_name": "", "email": "", "errors": {}}
        )


async def signup_submit(request: Request):
    form = await forms.read_form(request)
    display_name = forms.field(form, "display_name")
    email = forms.field(form, "email").lower()
    password = forms.raw_field(form, "password")

    errors: dict[str, str] = {}
    if len(display_name) < 2:
        errors["display_name"] = "Enter the name your teammates will recognise."
    if not EMAIL_PATTERN.match(email):
        errors["email"] = "Enter a valid e-mail address, for example you@company.com."
    if len(password) < security.MIN_PASSWORD_LENGTH:
        errors["password"] = (
            f"Use at least {security.MIN_PASSWORD_LENGTH} characters so the account stays secure."
        )

    with db.transaction() as conn:
        if not errors.get("email") and users_repo.email_exists(conn, email):
            errors["email"] = "Email already registered. Sign in instead."
        if errors:
            return views.render(
                request,
                conn,
                "signup.html",
                {"display_name": display_name, "email": email, "errors": errors},
                status_code=400,
            )
        user_id = users_repo.create_user(
            conn, email=email, display_name=display_name, password=password
        )
        user = users_repo.get_by_id(conn, user_id)
        if user is None:  # pragma: no cover - the row was just inserted
            return RedirectResponse("/login", status_code=303)
        security.sign_in(request, conn, user)
        return RedirectResponse("/dashboard", status_code=303)


async def logout(request: Request):
    await forms.read_form(request)  # CSRF-checked
    with db.transaction() as conn:
        security.sign_out(request, conn)
    return RedirectResponse("/catalog?notice=signed-out", status_code=303)
