from __future__ import annotations

from typing import Any


def format_display_date(value: Any) -> str:
    if not value:
        return "—"

    try:
        from datetime import datetime

        text_value = str(value).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text_value)
        return parsed.strftime("%d/%m/%Y")
    except Exception:
        return str(value)


def mask_email(value: Any) -> str:
    """Retourne une version non sensible d'une adresse email pour les pages publiques."""
    if not value or "@" not in str(value):
        return "Non disponible"

    local_part, domain = str(value).split("@", 1)
    if not local_part or not domain:
        return "Non disponible"

    visible_local = local_part[:2] if len(local_part) > 2 else local_part[:1]
    return f"{visible_local}…@{domain}"
