from __future__ import annotations

import secrets

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import get_auth_password, get_auth_username
from app.security import (
    AUTH_COOKIE_MAX_AGE,
    AUTH_COOKIE_NAME,
    _is_auth_cookie_valid,
    _make_auth_cookie,
    _safe_next_url,
)

router = APIRouter(tags=["auth"])
templates = Jinja2Templates(directory="templates")


@router.get("/auth/login", response_class=HTMLResponse)
async def auth_login_page(request: Request, next: str | None = None):
    """Display the login page used by Nginx auth_request and FastAPI admin routes."""
    next_url = _safe_next_url(next)
    if _is_auth_cookie_valid(request):
        return RedirectResponse(url=next_url, status_code=303)
    return templates.TemplateResponse("auth_login.html", {"request": request, "error": None, "next_url": next_url})


@router.post("/auth/login")
async def auth_login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next_url: str = Form("/"),
):
    """Validate credentials and set the signed admin session cookie."""
    target_url = _safe_next_url(next_url)
    credentials_ok = secrets.compare_digest(username, get_auth_username()) and secrets.compare_digest(
        password,
        get_auth_password(),
    )
    if not credentials_ok:
        return templates.TemplateResponse(
            "auth_login.html",
            {"request": request, "error": "Identifiant ou mot de passe incorrect", "next_url": target_url},
            status_code=401,
        )

    response = RedirectResponse(url=target_url, status_code=303)
    response.set_cookie(
        AUTH_COOKIE_NAME,
        _make_auth_cookie(username),
        max_age=AUTH_COOKIE_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return response


@router.get("/auth/check")
async def auth_check(request: Request):
    """Internal endpoint for Nginx auth_request: 204 when authorized, 401 otherwise."""
    if _is_auth_cookie_valid(request):
        return Response(status_code=204)
    return Response(status_code=401)


@router.get("/auth/logout")
async def auth_logout():
    """Delete the admin session cookie and redirect to the login page."""
    response = RedirectResponse(url="/auth/login", status_code=303)
    response.delete_cookie(AUTH_COOKIE_NAME)
    return response