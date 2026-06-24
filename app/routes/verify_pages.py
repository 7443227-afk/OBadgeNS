from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates


def create_verify_pages_router(
    *,
    templates: Jinja2Templates,
    require_admin_dependency: Callable[..., Any],
    collect_badge_record: Callable[[str], dict[str, Any] | None],
    build_issuer_check: Callable[[dict[str, Any]], dict[str, Any]],
    format_display_date: Callable[[Any], str],
    mask_email: Callable[[Any], str],
    build_blockchain_fallback: Callable[[dict[str, Any]], dict[str, Any]],
) -> APIRouter:
    router = APIRouter(tags=["verify-pages"])

    @router.get("/verify/badge/{assertion_id}", response_class=HTMLResponse)
    async def verify_badge_page(request: Request, assertion_id: str):
        """Affiche une page de vérification lisible par un humain pour un badge donné."""
        record = collect_badge_record(assertion_id)
        not_found = record is None

        if not_found:
            context = {
                "request": request,
                "assertion_id": assertion_id,
                "not_found": True,
                "status": "not_found",
                "status_label": "Badge introuvable",
                "status_tone": "warning",
                "badge": None,
            }
            return templates.TemplateResponse("verify_badge.html", context, status_code=404)

        public_assertion_url = record.get("public_assertion_url")
        is_revoked = bool(record.get("credential_status", {}).get("revoked"))
        status = "revoked" if is_revoked else ("valid" if record.get("has_json") else "partial")
        status_label = "Badge révoqué" if is_revoked else ("Badge valide" if status == "valid" else "Enregistrement incomplet")
        status_tone = "danger" if is_revoked else ("success" if status == "valid" else "secondary")

        context = {
            "request": request,
            "assertion_id": assertion_id,
            "not_found": False,
            "status": status,
            "status_label": status_label,
            "status_tone": status_tone,
            "badge": {
                **record,
                "verification_page_url": str(request.url),
                "raw_assertion_url": public_assertion_url,
                "blockchain_fallback": build_blockchain_fallback(record),
            },
        }
        return templates.TemplateResponse("verify_badge.html", context)

    @router.get("/verify/qr/{assertion_id}", response_class=HTMLResponse)
    async def verify_badge_qr_page(request: Request, assertion_id: str):
        """Affiche une page mobile minimale pour une vérification par QR."""
        record = collect_badge_record(assertion_id)

        if record is None:
            context = {
                "request": request,
                "assertion_id": assertion_id,
                "not_found": True,
                "hero_tone": "bad",
                "status_icon": "✕",
                "status_title": "Badge introuvable",
                "status_message": "Aucune preuve locale n’a été trouvée pour cet identifiant.",
                "badge": None,
            }
            return templates.TemplateResponse("verify_qr.html", context, status_code=404)

        assertion = record.get("assertion") if isinstance(record.get("assertion"), dict) else {}
        issuer_check = build_issuer_check(assertion)
        admin_recipient = assertion.get("admin_recipient", {}) if isinstance(assertion.get("admin_recipient"), dict) else {}
        is_revoked = bool(record.get("credential_status", {}).get("revoked"))
        is_valid = bool(record.get("has_json")) and not is_revoked
        is_obns = bool(issuer_check.get("is_local"))

        if is_revoked:
            hero_tone = "bad"
            status_icon = "!"
            status_title = "Badge révoqué"
            status_message = "Ce credential a été révoqué dans le registre OBadgeNS. Les ancrages prouvent l'historique du hash, pas sa validité actuelle."
        elif is_valid and is_obns:
            hero_tone = "ok"
            status_icon = "✓"
            status_title = "Badge vérifié"
            status_message = "Badge valide et émis par OBadgeNS."
        elif is_valid:
            hero_tone = "warn"
            status_icon = "!"
            status_title = "Badge valide"
            status_message = "Badge valide, mais émis par un autre organisme."
        else:
            hero_tone = "bad"
            status_icon = "✕"
            status_title = "Vérification incomplète"
            status_message = "Les preuves attendues sont incomplètes pour ce badge."

        context = {
            "request": request,
            "assertion_id": assertion_id,
            "not_found": False,
            "hero_tone": hero_tone,
            "status_icon": status_icon,
            "status_title": status_title,
            "status_message": status_message,
            "badge": {
                **record,
                "is_valid": is_valid,
                "is_obns": is_obns,
                "issuer_label": issuer_check.get("label") or record.get("issuer_name"),
                "issued_on_display": format_display_date(record.get("issued_on")),
                "recipient_name": admin_recipient.get("name") or "Non disponible",
                "recipient_email": mask_email(admin_recipient.get("email")),
                "full_verification_url": f"/verify/badge/{assertion_id}" if is_valid and is_obns else None,
                "blockchain_fallback": build_blockchain_fallback(record),
            },
        }
        return templates.TemplateResponse("verify_qr.html", context)

    @router.get("/verify-desk", response_class=HTMLResponse, dependencies=[Depends(require_admin_dependency)])
    async def verify_desk_page(request: Request):
        """Affiche une page de vérification simplifiée pour un usage secrétariat."""
        return templates.TemplateResponse("verify_desk.html", {"request": request})

    @router.get("/blockchain/verify", response_class=HTMLResponse)
    async def blockchain_verify_page(request: Request):
        """Affiche le vérificateur blockchain autonome servi par OBadgeNS.

        La page est volontairement statique côté navigateur : les paramètres EVM
        restent dans le fragment `#/evm/...` et ne sont pas envoyés au backend.
        """
        return templates.TemplateResponse("blockchain_verify.html", {"request": request})

    return router
