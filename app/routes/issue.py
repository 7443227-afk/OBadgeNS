from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response

from app.config import get_max_png_upload_bytes
from app.issuer import issue_badge as issue_json_badge
from app.issuer import issue_baked_badge as issue_png_badge
from app.security import require_admin
from app.upload_limits import ensure_image_pixels_within_limit, read_upload_limited

router = APIRouter(tags=["issue"], dependencies=[Depends(require_admin)])


@router.post("/issue")
async def issue(name: str = Form(...), email: str = Form(...)):
    """Reçoit les informations utilisateur et émet une Assertion Open Badges."""
    badge = issue_json_badge(name=name, email=email)
    return {"status": "issued", "badge": badge}


@router.post("/issue-baked")
async def issue_baked(
    name: str = Form(...),
    email: str = Form(...),
    badge_image: UploadFile | None = File(None),
):
    """Émet un badge Open Badges baked dans un PNG.

    Si *badge_image* est fourni (upload), il est utilisé comme base.
    Sinon le PNG par défaut ``data/badge.png`` est utilisé.
    """
    png_data = None
    if badge_image:
        png_data = await read_upload_limited(badge_image, get_max_png_upload_bytes(), label="PNG")
        ensure_image_pixels_within_limit(png_data, label="PNG")

    result = issue_png_badge(name=name, email=email, png_data=png_data)
    download_filename = result.get(
        "baked_download_filename",
        f"badge-{result['assertion_id']}.png",
    )
    return Response(
        content=result["baked_png_bytes"],
        media_type="image/png",
        headers={
            "Content-Disposition": f'attachment; filename="{download_filename}"',
            "X-OBadgeNS-Assertion-Id": result["assertion_id"],
        },
    )
