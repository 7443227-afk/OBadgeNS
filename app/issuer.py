from __future__ import annotations

import json
import logging
import secrets
from hashlib import sha256
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from app.baker import bake_badge, bake_badge_from_bytes
from app.config import (
    BAKED_DIR,
    BADGE_PNG,
    BADGECLASS_TEMPLATE,
    DEFAULT_BASE_URL,
    ISSUED_DIR as DATA_DIR,
    ISSUER_TEMPLATE,
    get_embed_admin_recipient,
    get_public_base_url,
    get_search_pepper,
)
from app.database import sync_assertion_record
from app.proofs import HashService, VerificationProof
from app.proofs.audit import AuditEvent
from app.proofs.audit_repository import AuditRepository
from app.proofs.repository import ProofRepository
from app.qr import make_verification_qr_url, overlay_qr_on_badge, overlay_text_on_badge


logger = logging.getLogger(__name__)


def _compose_public_base_url() -> str:
    return get_public_base_url()


def get_base_url() -> str:
    return _compose_public_base_url() or DEFAULT_BASE_URL


def _build_baked_download_filename(issued_on: str) -> str:
    try:
        parsed = datetime.fromisoformat(issued_on.replace("Z", "+00:00"))
        date_part = parsed.strftime("%d%m%y")
    except Exception:
        date_part = datetime.now(timezone.utc).strftime("%d%m%y")

    BAKED_DIR.mkdir(parents=True, exist_ok=True)
    existing_files = sorted(path for path in BAKED_DIR.glob("*.png"))
    sequence = len(existing_files) + 1
    return f"{sequence}_obns_{date_part}.png"


def _load_template(path: Path) -> dict:
    """Charge un template JSON et remplace ${BASE_URL} par la valeur réelle."""
    content = path.read_text(encoding="utf-8")
    content = content.replace("${BASE_URL}", get_base_url())
    return json.loads(content)


def _load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _make_recipient_hash(email: str, salt: str) -> str:
    normalized_email = email.strip().lower().encode("utf-8")
    return "sha256$" + sha256(normalized_email + salt.encode("utf-8")).hexdigest()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def make_search_hash(value: str) -> str:
    normalized_value = value.encode("utf-8")
    return "sha256$" + sha256(normalized_value + get_search_pepper().encode("utf-8")).hexdigest()


def make_search_metadata(name: str, email: str) -> dict:
    return {
        "name_hash": make_search_hash(normalize_name(name)),
        "email_hash": make_search_hash(normalize_email(email)),
    }


def make_admin_recipient_metadata(name: str, email: str) -> dict:
    metadata = {"name": name.strip()}
    if get_embed_admin_recipient():
        metadata["email"] = normalize_email(email)
    return metadata


def make_private_recipient_metadata(name: str, email: str) -> dict:
    """Construit les données opérateur réservées au registre local SQLite."""
    return {"name": name.strip(), "email": normalize_email(email)}


def _build_default_evidence(base_url: str, assertion_id: str, name: str) -> list[dict]:
    return [
        {
            "id": f"{base_url}/evidence/{assertion_id}",
            "type": "Evidence",
            "narrative": f"Validation pédagogique du parcours OBadgeNS pour {name.strip()}.",
            "genre": "assessment",
        }
    ]


def _build_default_expiration(issued_on: str) -> str:
    issued_dt = datetime.fromisoformat(issued_on)
    return (issued_dt + timedelta(days=365)).isoformat()


def _build_enriched_assertion(
    *,
    assertion_url: str,
    badge_url: str,
    issuer_url: str,
    base_url: str,
    assertion_id: str,
    issued_on: str,
    name: str,
    email: str,
) -> dict:
    return {
        "@context": "https://w3id.org/openbadges/v2",
        "@language": "fr-FR",
        "id": assertion_url,
        "type": "Assertion",
        "url": assertion_url,
        "recipient": _make_recipient(email),
        "issuedOn": issued_on,
        "expires": _build_default_expiration(issued_on),
        "evidence": _build_default_evidence(base_url, assertion_id, name),
        "verification": {
            "type": "HostedBadge",
            "url": assertion_url,
        },
        "badge": badge_url,
        "issuer": issuer_url,
        "admin_recipient": make_admin_recipient_metadata(name=name, email=email),
        "search": make_search_metadata(name=name, email=email),
    }


def creer_preuve_locale(assertion_id: str, assertion: dict) -> dict | None:
    """Crée une preuve locale sans bloquer le flux d'émission."""

    try:
        hash_service = HashService()
        preuve = VerificationProof(
            assertion_id=assertion_id,
            credential_hash=hash_service.calculer_hash(assertion),
            canonical_payload=hash_service.construire_payload_canonique(assertion),
        )
        preuve_stockee = ProofRepository().sauvegarder(preuve)
        enregistrer_evenement_audit(
            "proof_created",
            assertion_id=assertion_id,
            credential_hash=preuve_stockee.get("credential_hash"),
            payload={"anchoring_status": preuve_stockee.get("anchoring_status")},
        )
        return preuve_stockee
    except Exception:
        logger.exception("Échec de création de la preuve locale pour l'assertion %s", assertion_id)
        return None


def enregistrer_evenement_audit(
    event_type: str,
    *,
    assertion_id: str | None = None,
    credential_hash: str | None = None,
    actor: str | None = None,
    payload: dict | None = None,
) -> dict | None:
    """Enregistre un événement d'audit sans bloquer le flux métier."""

    try:
        return AuditRepository().enregistrer(
            AuditEvent(
                event_type=event_type,
                actor=actor,
                assertion_id=assertion_id,
                credential_hash=credential_hash,
                payload=payload or {},
            )
        )
    except Exception:
        logger.exception("Échec d'enregistrement de l'événement audit %s", event_type)
        return None


def _make_recipient(email: str) -> dict:
    salt = secrets.token_hex(8)
    return {
        "type": "email",
        "hashed": True,
        "salt": salt,
        "identity": _make_recipient_hash(email, salt),
    }


def issue_badge(name: str, email: str) -> dict:
    """Crée une assertion Open Badges minimale, l'enregistre en JSON, puis la retourne."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    issuer = _load_template(ISSUER_TEMPLATE)
    badgeclass = _load_template(BADGECLASS_TEMPLATE)

    assertion_id = str(uuid4())
    issued_on = datetime.now(timezone.utc).isoformat()

    # URLs de référence pour HostedBadge
    base_url = get_base_url()
    issuer_url = f"{base_url}/issuers/main"
    badge_url = f"{base_url}/badges/blockchain-foundations"
    assertion_url = f"{base_url}/assertions/{assertion_id}"

    badge_data = _build_enriched_assertion(
        assertion_url=assertion_url,
        badge_url=badge_url,
        issuer_url=issuer_url,
        base_url=base_url,
        assertion_id=assertion_id,
        issued_on=issued_on,
        name=name,
        email=email,
    )

    badge_path = DATA_DIR / f"{assertion_id}.json"
    with badge_path.open("w", encoding="utf-8") as file:
        json.dump(badge_data, file, ensure_ascii=False, indent=2)

    sync_assertion_record(assertion_id, badge_data, private_recipient=make_private_recipient_metadata(name, email))
    preuve_locale = creer_preuve_locale(assertion_id, badge_data)
    enregistrer_evenement_audit(
        "credential_issued",
        assertion_id=assertion_id,
        credential_hash=preuve_locale.get("credential_hash") if preuve_locale else None,
        payload={"issuance_mode": "json"},
    )

    return {
        "assertion_id": assertion_id,
        "assertion": badge_data,
        "issuer": issuer,
        "badgeclass": badgeclass,
        "proof": preuve_locale,
    }


def issue_baked_badge(name: str, email: str, png_data: bytes | None = None) -> dict:
    """Crée une assertion Open Badges, la bake dans un PNG et la sauvegarde.

    Si *png_data* est fourni (upload), il est utilisé comme base.
    Sinon, le PNG par défaut ``data/badge.png`` est utilisé.

    Retourne un dictionnaire contenant l'assertion, le PNG baké (bytes),
    et les métadonnées associées.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BAKED_DIR.mkdir(parents=True, exist_ok=True)

    issuer = _load_template(ISSUER_TEMPLATE)
    badgeclass = _load_template(BADGECLASS_TEMPLATE)

    assertion_id = str(uuid4())
    issued_on = datetime.now(timezone.utc).isoformat()
    baked_download_filename = _build_baked_download_filename(issued_on)

    # URLs de référence pour HostedBadge
    base_url = get_base_url()
    issuer_url = f"{base_url}/issuers/main"
    badge_url = f"{base_url}/badges/blockchain-foundations"
    assertion_url = f"{base_url}/assertions/{assertion_id}"
    verification_page_url = make_verification_qr_url(base_url, assertion_id)

    assertion = _build_enriched_assertion(
        assertion_url=assertion_url,
        badge_url=badge_url,
        issuer_url=issuer_url,
        base_url=base_url,
        assertion_id=assertion_id,
        issued_on=issued_on,
        name=name,
        email=email,
    )

    # Sauvegarde de l'assertion JSON
    badge_path = DATA_DIR / f"{assertion_id}.json"
    with badge_path.open("w", encoding="utf-8") as file:
        json.dump(assertion, file, ensure_ascii=False, indent=2)

    sync_assertion_record(assertion_id, assertion, private_recipient=make_private_recipient_metadata(name, email))
    preuve_locale = creer_preuve_locale(assertion_id, assertion)
    enregistrer_evenement_audit(
        "credential_issued",
        assertion_id=assertion_id,
        credential_hash=preuve_locale.get("credential_hash") if preuve_locale else None,
        payload={"issuance_mode": "baked_png"},
    )

    # Composition visuelle du badge avec QR avant baking Open Badges.
    if png_data:
        source_png = png_data
    else:
        source_png = BADGE_PNG.read_bytes()

    qr_ready_png = overlay_qr_on_badge(source_png, verification_page_url)
    baked_png = bake_badge_from_bytes(qr_ready_png, assertion)

    baked_path = BAKED_DIR / f"{assertion_id}.png"
    baked_path.write_bytes(baked_png)

    return {
        "assertion_id": assertion_id,
        "assertion": assertion,
        "baked_png_path": str(baked_path),
        "baked_download_filename": baked_download_filename,
        "baked_png_bytes": baked_png,
        "verification_page_url": verification_page_url,
        "issuer": issuer,
        "badgeclass": badgeclass,
        "proof": preuve_locale,
    }


def issue_baked_badge_from_template(
    *,
    name: str,
    email: str,
    template: dict,
    field_values: dict | None = None,
    png_data: bytes | None = None,
) -> dict:
    """Émet un PNG baked à partir d'un modèle visuel du constructeur."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BAKED_DIR.mkdir(parents=True, exist_ok=True)

    issuer = _load_template(ISSUER_TEMPLATE)
    badgeclass = _load_template(BADGECLASS_TEMPLATE)
    field_values = field_values or {}

    assertion_id = str(uuid4())
    issued_on = datetime.now(timezone.utc).isoformat()
    baked_download_filename = _build_baked_download_filename(issued_on)

    base_url = get_base_url()
    issuer_url = f"{base_url}/issuers/main"
    badge_url = f"{base_url}/badges/blockchain-foundations"
    assertion_url = f"{base_url}/assertions/{assertion_id}"
    verification_page_url = make_verification_qr_url(base_url, assertion_id)

    assertion = _build_enriched_assertion(
        assertion_url=assertion_url,
        badge_url=badge_url,
        issuer_url=issuer_url,
        base_url=base_url,
        assertion_id=assertion_id,
        issued_on=issued_on,
        name=name,
        email=email,
    )
    assertion["obns_template"] = {
        "id": template.get("id"),
        "name": template.get("name"),
        "schema_id": template.get("schema_id"),
    }
    assertion["field_values"] = field_values

    badge_path = DATA_DIR / f"{assertion_id}.json"
    with badge_path.open("w", encoding="utf-8") as file:
        json.dump(assertion, file, ensure_ascii=False, indent=2)

    sync_assertion_record(assertion_id, assertion, private_recipient=make_private_recipient_metadata(name, email))
    preuve_locale = creer_preuve_locale(assertion_id, assertion)
    enregistrer_evenement_audit(
        "credential_issued",
        assertion_id=assertion_id,
        credential_hash=preuve_locale.get("credential_hash") if preuve_locale else None,
        payload={"issuance_mode": "template_baked_png", "template_id": template.get("id")},
    )

    source_png = png_data or BADGE_PNG.read_bytes()
    render_values = {
        "name": name,
        "recipient_name": name,
        "email": email,
        "recipient_email": email,
        **field_values,
    }
    rendered_png = overlay_text_on_badge(source_png, template.get("text_overlays", []), field_values=render_values)
    qr_ready_png = overlay_qr_on_badge(
        rendered_png,
        verification_page_url,
        placement=template.get("qr_code_placement", "bottom-right"),
        size_ratio=float(template.get("qr_code_size", 0.22)),
        offset_x=int(template.get("qr_code_offset_x", 0)),
        offset_y=int(template.get("qr_code_offset_y", 0)),
        foreground_color=template.get("qr_code_foreground_color", "#000000"),
        background_color=template.get("qr_code_background_color", "#FFFFFF"),
        error_correction=template.get("qr_code_error_correction", "M"),
        border=int(template.get("qr_code_border", 2)),
    )
    baked_png = bake_badge_from_bytes(qr_ready_png, assertion)

    baked_path = BAKED_DIR / f"{assertion_id}.png"
    baked_path.write_bytes(baked_png)

    return {
        "assertion_id": assertion_id,
        "assertion": assertion,
        "baked_png_path": str(baked_path),
        "baked_download_filename": baked_download_filename,
        "baked_png_bytes": baked_png,
        "verification_page_url": verification_page_url,
        "issuer": issuer,
        "badgeclass": badgeclass,
        "proof": preuve_locale,
    }
