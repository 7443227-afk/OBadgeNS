from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.config import get_default_anchoring_provider, get_max_png_upload_bytes
from app.database import delete_assertion_record, sync_assertion_record
from app.issuer import enregistrer_evenement_audit
from app.proofs.anchoring_repository import AnchoringRepository
from app.proofs.anchoring_service import AnchoringService
from app.proofs.blockchain_revocation_repository import BlockchainRevocationRepository
from app.proofs.repository import ProofRepository
from app.proofs.revocation_repository import RevocationRepository
from app.upload_limits import ensure_image_pixels_within_limit, read_upload_limited
from app.verifier import verify_baked_badge


def create_admin_router(
    *,
    require_admin_dependency: Callable[..., Any],
    list_badge_records: Callable[[], list[dict[str, Any]]],
    dashboard_stats: Callable[[list[dict[str, Any]]], dict[str, Any]],
    matches_search_query: Callable[[dict[str, Any], str], bool],
    is_probable_email: Callable[[str], bool],
    collect_badge_record: Callable[..., dict[str, Any] | None],
    extract_assertion_id: Callable[[dict[str, Any]], str],
    find_related_badges: Callable[..., list[dict[str, Any]]],
    build_issuer_check: Callable[[dict[str, Any]], dict[str, Any]],
    format_display_date: Callable[[Any], str],
    build_revocation_status: Callable[[str], dict[str, Any]],
    build_blockchain_revocation_status: Callable[[str], dict[str, Any]],
    blockchain_revocation_summary: Callable[..., dict[str, Any]],
    publish_blockchain_revocation: Callable[..., dict[str, Any]],
    latest_transaction_for_provider: Callable[[list[dict[str, Any]], str], dict[str, Any] | None],
    select_anchoring_summary_transaction: Callable[..., dict[str, Any]],
    anchoring_provider_status: Callable[..., dict[str, Any]],
    build_audit_trail: Callable[[str], dict[str, Any]],
    safe_load_json: Callable[[Path], dict[str, Any] | None],
    get_issued_dir: Callable[[], Path],
    get_baked_dir: Callable[[], Path],
) -> APIRouter:
    """Create admin/API routes while keeping compatibility hooks in app.main.

    The router receives helpers from ``app.main`` so existing tests can continue
    monkeypatching main-level functions and runtime directories during this
    incremental modularisation phase.
    """

    router = APIRouter(prefix="/api", tags=["admin"], dependencies=[Depends(require_admin_dependency)])

    @router.get("/dashboard/stats")
    async def api_dashboard_stats():
        records = list_badge_records()
        return dashboard_stats(records)

    @router.get("/badges")
    async def api_list_badges():
        records = list_badge_records()
        return {"items": records, "stats": dashboard_stats(records)}

    @router.get("/badges/search")
    async def api_search_badges(query: str):
        records = list_badge_records()
        matched = [record for record in records if matches_search_query(record, query)]
        return {
            "items": matched,
            "stats": dashboard_stats(matched),
            "query": query,
            "mode": "email" if is_probable_email(query) else "name-or-text",
        }

    @router.post("/verify-desk/png")
    async def api_verify_desk_png(badge: UploadFile = File(...)):
        """Workflow simplifié : upload PNG, vérification et recherche de certificats liés."""
        png_data = await read_upload_limited(badge, get_max_png_upload_bytes(), label="PNG")
        ensure_image_pixels_within_limit(png_data, label="PNG")
        result = verify_baked_badge(png_data)

        if not result.get("valid"):
            return {
                "valid": False,
                "error": result.get("error", "Impossible de vérifier le PNG"),
                "summary": None,
                "related_badges": [],
            }

        assertion = result.get("assertion") or {}
        assertion_id = extract_assertion_id(assertion)
        related_badges = find_related_badges(assertion, current_assertion_id=assertion_id)
        search_data = assertion.get("search", {}) if isinstance(assertion.get("search"), dict) else {}
        admin_recipient = assertion.get("admin_recipient", {}) if isinstance(assertion.get("admin_recipient"), dict) else {}

        return {
            "valid": True,
            "summary": result.get("summary"),
            "assertion_id": assertion_id,
            "assertion": assertion,
            "issuer_check": build_issuer_check(assertion),
            "recipient_display": {
                "name": admin_recipient.get("name") or "Non disponible",
                "email": admin_recipient.get("email") or "Non disponible",
                "issued_on": format_display_date(assertion.get("issuedOn")),
            },
            "related_badges": related_badges,
            "search_capabilities": {
                "has_email_hash": bool(search_data.get("email_hash")),
                "has_name_hash": bool(search_data.get("name_hash")),
                "can_find_related_by_email": bool(search_data.get("email_hash")),
                "can_find_related_by_name": bool(search_data.get("name_hash")),
            },
        }

    @router.get("/badges/{assertion_id}")
    async def api_get_badge(assertion_id: str):
        record = collect_badge_record(assertion_id)
        if not record:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        png_inspection = None
        png_path = get_baked_dir() / f"{assertion_id}.png"
        if png_path.exists():
            png_inspection = verify_baked_badge(png_path.read_bytes())

        return {
            **record,
            "png_preview_url": record["png_url"] if record.get("has_png") else None,
            "png_inspection": png_inspection,
        }

    @router.get("/badges/{assertion_id}/proof")
    async def api_get_badge_proof(assertion_id: str):
        """Retourne la preuve locale associée à un badge."""

        proof = ProofRepository().trouver_par_assertion(assertion_id)
        if not proof:
            raise HTTPException(status_code=404, detail="Preuve locale introuvable")

        return {
            "assertion_id": proof["assertion_id"],
            "proof_version": proof["proof_version"],
            "hash_algorithm": proof["hash_algorithm"],
            "canonicalization": proof["canonicalization"],
            "credential_hash": proof["credential_hash"],
            "anchoring_status": proof["anchoring_status"],
            "created_at": proof["created_at"],
            "updated_at": proof["updated_at"],
        }

    @router.post("/badges/{assertion_id}/revoke")
    async def api_revoke_badge(assertion_id: str, payload: dict[str, Any] | None = Body(default=None)):
        """Marque un badge comme révoqué localement, avec publication blockchain optionnelle."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        payload = payload or {}
        revocation = RevocationRepository().revoquer(
            assertion_id,
            reason_category=payload.get("reason_category"),
            actor=payload.get("actor") or "admin",
        )
        proof = ProofRepository().trouver_par_assertion(assertion_id)
        enregistrer_evenement_audit(
            "credential_revoked",
            assertion_id=assertion_id,
            credential_hash=proof.get("credential_hash") if proof else None,
            actor=revocation.get("actor"),
            payload={"reason_category": revocation.get("reason_category")},
        )
        blockchain_revocation = None
        if payload.get("request_evm_revocation") is True:
            if proof and proof.get("credential_hash"):
                blockchain_revocation = publish_blockchain_revocation(
                    assertion_id,
                    str(proof["credential_hash"]),
                    provider=str(payload.get("blockchain_provider") or "evm"),
                    actor=revocation.get("actor"),
                )
            else:
                blockchain_revocation = BlockchainRevocationRepository().enregistrer(
                    assertion_id=assertion_id,
                    credential_hash="",
                    provider=str(payload.get("blockchain_provider") or "evm"),
                    status="failed",
                    error_message="Preuve locale introuvable : révocation blockchain impossible.",
                )
        return {
            "assertion_id": revocation["assertion_id"],
            "revoked": revocation["revoked"],
            "reason_category": revocation["reason_category"],
            "actor": revocation["actor"],
            "created_at": revocation["created_at"],
            "updated_at": revocation["updated_at"],
            "blockchain_revocation": blockchain_revocation_summary(blockchain_revocation),
        }

    @router.get("/badges/{assertion_id}/revocation")
    async def api_get_badge_revocation(assertion_id: str):
        """Retourne le statut de révocation locale associé à un badge."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        revocation_status = build_revocation_status(assertion_id)
        return {
            "assertion_id": assertion_id,
            **revocation_status,
            "blockchain_revocation": build_blockchain_revocation_status(assertion_id),
        }

    @router.post("/badges/{assertion_id}/revoke/blockchain")
    async def api_revoke_badge_blockchain(assertion_id: str, payload: dict[str, Any] | None = Body(default=None)):
        """Publie explicitement la révocation EVM d'un badge déjà révoqué localement."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")
        if not RevocationRepository().est_revoque(assertion_id):
            raise HTTPException(status_code=409, detail="Révocation locale requise avant publication blockchain")
        proof = ProofRepository().trouver_par_assertion(assertion_id)
        if not proof:
            raise HTTPException(status_code=404, detail="Preuve locale introuvable")

        payload = payload or {}
        stored = publish_blockchain_revocation(
            assertion_id,
            str(proof["credential_hash"]),
            provider=str(payload.get("provider") or "evm"),
            actor=payload.get("actor") or "admin",
        )
        return {
            "assertion_id": assertion_id,
            "blockchain_revocation": blockchain_revocation_summary(stored),
        }

    @router.post("/badges/{assertion_id}/anchor")
    async def api_anchor_badge(assertion_id: str, payload: dict[str, Any] | None = Body(default=None)):
        """Crée et traite une demande d'ancrage local pour un badge."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        payload = payload or {}
        provider = payload.get("provider") or get_default_anchoring_provider()
        actor = payload.get("actor") or "admin"
        process_immediately = payload.get("process", True)
        service = AnchoringService()

        try:
            transaction = service.demander_ancrage(assertion_id, provider=provider, actor=actor)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        if process_immediately:
            transaction = service.traiter_transaction(transaction["id"], provider=provider, actor=actor)

        return {
            "assertion_id": assertion_id,
            "transaction": transaction,
        }

    @router.get("/badges/{assertion_id}/anchoring")
    async def api_get_badge_anchoring(assertion_id: str):
        """Retourne les transactions d'ancrage locales associées à un badge."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        transactions = AnchoringRepository().lister_par_assertion(assertion_id)
        latest = transactions[-1] if transactions else None
        latest_mock = latest_transaction_for_provider(transactions, "mock")
        latest_evm = latest_transaction_for_provider(transactions, "evm")
        summary = select_anchoring_summary_transaction(latest_mock, latest_evm, latest) if latest else None
        return {
            "assertion_id": assertion_id,
            "latest_status": summary.get("status") if summary else "not_requested",
            "latest_provider": summary.get("provider") if summary else None,
            "mock": anchoring_provider_status(latest_mock, provider="mock"),
            "evm": anchoring_provider_status(latest_evm, provider="evm"),
            "items": transactions,
        }

    @router.get("/badges/{assertion_id}/audit")
    async def api_get_badge_audit(assertion_id: str):
        """Retourne l'historique d'audit local associé à un badge."""

        if collect_badge_record(assertion_id) is None:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        audit_trail = build_audit_trail(assertion_id)
        return {
            "assertion_id": assertion_id,
            **audit_trail,
        }

    @router.get("/badges/{assertion_id}/json")
    async def api_download_badge_json(assertion_id: str):
        file_path = get_issued_dir() / f"{assertion_id}.json"
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="JSON du badge introuvable")
        return FileResponse(file_path, media_type="application/json", filename=f"{assertion_id}.json")

    @router.get("/badges/{assertion_id}/png")
    async def api_download_badge_png(assertion_id: str):
        file_path = get_baked_dir() / f"{assertion_id}.png"
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="PNG du badge introuvable")
        return FileResponse(file_path, media_type="image/png", filename=f"{assertion_id}.png")

    @router.get("/badges/{assertion_id}/inspect")
    async def api_inspect_badge_png(assertion_id: str):
        file_path = get_baked_dir() / f"{assertion_id}.png"
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="PNG du badge introuvable")
        return verify_baked_badge(file_path.read_bytes())

    @router.put("/badges/{assertion_id}")
    async def api_update_badge(assertion_id: str, payload: dict[str, Any] = Body(...)):
        file_path = get_issued_dir() / f"{assertion_id}.json"
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="Badge introuvable")

        assertion = safe_load_json(file_path)
        if not assertion or assertion.get("type") != "Assertion":
            raise HTTPException(status_code=400, detail="Assertion de badge invalide")

        updated_assertion = payload.get("assertion") if isinstance(payload.get("assertion"), dict) else payload
        if updated_assertion.get("type") != "Assertion":
            raise HTTPException(status_code=400, detail="La charge utile doit être une assertion Open Badges")

        updated_assertion["id"] = assertion.get("id")
        if assertion.get("url"):
            updated_assertion["url"] = assertion.get("url")

        file_path.write_text(json.dumps(updated_assertion, ensure_ascii=False, indent=2), encoding="utf-8")
        sync_assertion_record(assertion_id, updated_assertion)
        record = collect_badge_record(assertion_id, updated_assertion)
        return {"status": "updated", "item": record}

    @router.delete("/badges/{assertion_id}")
    async def api_delete_badge(assertion_id: str):
        json_path = get_issued_dir() / f"{assertion_id}.json"
        png_path = get_baked_dir() / f"{assertion_id}.png"

        deleted = []
        if json_path.exists():
            json_path.unlink()
            delete_assertion_record(assertion_id)
            deleted.append("json")
        if png_path.exists():
            png_path.unlink()
            deleted.append("png")

        if not deleted:
            raise HTTPException(status_code=404, detail="Badge introuvable")

        return {"status": "deleted", "assertion_id": assertion_id, "deleted": deleted}

    return router