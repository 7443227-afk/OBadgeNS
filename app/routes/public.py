from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.config import get_max_png_upload_bytes
from app.upload_limits import ensure_image_pixels_within_limit, read_upload_limited
from app.verifier import deep_verify_baked_badge, verify_badge, verify_baked_badge


def create_console_router(
    *,
    templates: Jinja2Templates,
    require_admin_dependency: Callable[..., Any],
    get_data_base: Callable[[], Path],
) -> APIRouter:
    """Create routes for the operator console and static badge asset."""

    router = APIRouter(tags=["console"])

    @router.get("/", response_class=HTMLResponse, dependencies=[Depends(require_admin_dependency)])
    async def index(request: Request):
        """Affiche la nouvelle console d'administration OBadgeNS."""
        return templates.TemplateResponse("index.html", {"request": request})

    @router.get("/legacy", response_class=HTMLResponse, dependencies=[Depends(require_admin_dependency)])
    async def legacy_index(request: Request):
        """Affiche l'ancienne interface pour rollback rapide."""
        return templates.TemplateResponse("index_legacy.html", {"request": request})

    @router.get("/badge.png")
    async def get_badge_png():
        """Télécharge l'image badge par défaut (pour baking local ou référence)."""
        return FileResponse(get_data_base() / "badge.png", media_type="image/png")

    return router


def create_verification_api_router(
    *,
    fetch_url: Callable[[str], Awaitable[dict[str, Any] | None]],
) -> APIRouter:
    """Create public verification API routes."""

    router = APIRouter(tags=["verification-api"])

    @router.get("/verify/{badge_id}")
    async def verify(badge_id: str):
        """Vérifie l'existence d'une Assertion Open Badges via son identifiant."""
        return verify_badge(badge_id=badge_id)

    @router.get("/verify")
    async def verify_query(badge_id: str):
        """Permet la vérification via query string (?badge_id=...)."""
        return verify_badge(badge_id=badge_id)

    @router.post("/verify-baked")
    async def verify_baked(badge: UploadFile = File(...), deep: bool = False):
        """Vérifie un badge Open Badges à partir d'un PNG baked uploadé."""
        png_data = await read_upload_limited(badge, get_max_png_upload_bytes(), label="PNG")
        ensure_image_pixels_within_limit(png_data, label="PNG")
        return deep_verify_baked_badge(png_data) if deep else verify_baked_badge(png_data)

    @router.post("/verify-online")
    async def verify_online(
        assertion_url: str | None = Form(None),
        badge_file: UploadFile | None = File(None),
    ):
        """Vérifie un badge en résolvant toutes les URLs publiques de la chaîne."""

        assertion = None

        if badge_file:
            png_data = await read_upload_limited(badge_file, get_max_png_upload_bytes(), label="PNG")
            ensure_image_pixels_within_limit(png_data, label="PNG")
            result = verify_baked_badge(png_data)
            if not result["valid"]:
                return {"valid": False, "error": result.get("error", "Échec de l'extraction de l'assertion")}
            assertion = result["assertion"]
        elif assertion_url:
            assertion = await fetch_url(assertion_url)
            if not assertion or assertion.get("type") != "Assertion":
                return {"valid": False, "error": "Impossible de récupérer une assertion valide depuis cette URL"}
        else:
            return JSONResponse(
                status_code=400,
                content={"error": "Fournissez soit assertion_url, soit badge_file"},
            )

        badge_ref = assertion.get("badge", "")
        issuer_ref = assertion.get("issuer", "")

        badge_data = None
        issuer_data = None

        if isinstance(badge_ref, str) and badge_ref.startswith("http"):
            badge_data = await fetch_url(badge_ref)
        if isinstance(issuer_ref, str) and issuer_ref.startswith("http"):
            issuer_data = await fetch_url(issuer_ref)

        chain_valid = True
        chain_notes = []

        if badge_data is None and isinstance(badge_ref, str):
            chain_valid = False
            chain_notes.append(f"BadgeClass inaccessible : {badge_ref}")
        if issuer_data is None and isinstance(issuer_ref, str):
            chain_valid = False
            chain_notes.append(f"Issuer inaccessible : {issuer_ref}")

        if badge_data and issuer_ref:
            badge_issuer = badge_data.get("issuer", "")
            if isinstance(badge_issuer, str) and badge_issuer != issuer_ref:
                chain_valid = False
                chain_notes.append("BadgeClass.issuer ne correspond pas à assertion.issuer")

        if not chain_notes:
            chain_notes.append("Chaîne complète validée")

        return {
            "valid": chain_valid,
            "assertion": assertion,
            "chain": {
                "badge_class": badge_data,
                "issuer": issuer_data,
                "notes": chain_notes,
            },
            "summary": {
                "assertion_id": assertion.get("id", "unknown"),
                "badge_name": badge_ref.split("/")[-1].replace("-", " ").title() if isinstance(badge_ref, str) else "unknown",
                "issuer_name": issuer_ref.split("/")[-1].title() if isinstance(issuer_ref, str) else "unknown",
                "recipient_name": assertion.get("recipient", {}).get("name", "unknown"),
                "issued_on": assertion.get("issuedOn"),
            },
        }

    return router


def create_openbadges_router(
    *,
    serve_template_json: Callable[[str], JSONResponse],
    serve_json_file: Callable[[Path], JSONResponse],
    get_data_base: Callable[[], Path],
) -> APIRouter:
    """Create public Open Badges hosted-resource routes."""

    router = APIRouter(tags=["openbadges"])

    @router.get("/issuers/{issuer_id}")
    async def get_issuer(issuer_id: str):
        """Sert le profil de l'émetteur à une URL publique."""
        return serve_template_json("issuer_template.json")

    @router.get("/badges/{badge_slug}")
    async def get_badge_class(badge_slug: str):
        """Sert la définition du badge à une URL publique."""
        return serve_template_json("badgeclass_template.json")

    @router.get("/assertions/{assertion_id}")
    async def get_assertion(assertion_id: str):
        """Sert une assertion Open Badges à une URL publique."""
        return serve_json_file(get_data_base() / "issued" / f"{assertion_id}.json")

    @router.get("/assets/{asset_name}")
    async def get_asset(asset_name: str):
        """Sert les assets statiques (images de badge, logo émetteur, etc.)."""
        if "/" in asset_name or "\\" in asset_name or asset_name in {".", ".."}:
            return JSONResponse(status_code=400, content={"error": "Nom d'asset invalide"})

        base_dir = get_data_base().resolve()
        asset_path = (base_dir / asset_name).resolve()
        if not asset_path.is_relative_to(base_dir):
            return JSONResponse(status_code=400, content={"error": "Nom d'asset invalide"})
        if not asset_path.exists() or not asset_path.is_file():
            return JSONResponse(status_code=404, content={"error": "Asset introuvable"})
        return FileResponse(asset_path, media_type="image/png")

    return router