from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models import Campaign, CampaignImage, ImageKind, User, UserRole
from app.services import storage

router = APIRouter(prefix="/api/files", tags=["files"])


def _can_access(campaign: Campaign, user: User) -> bool:
    return campaign.rescuer_id == user.id or user.role in (
        UserRole.REVIEWER.value,
        UserRole.ADMIN.value,
    )


def _image_response(data: bytes) -> Response:
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "inline",
        },
    )


@router.get("/campaigns/{campaign_id}/pet/{image_id}")
def get_pet_image(
    campaign_id: int,
    image_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or not _can_access(campaign, user):
        raise HTTPException(status_code=404, detail="Not found")
    image = db.get(CampaignImage, image_id)
    if image is None or image.campaign_id != campaign.id or image.kind != ImageKind.PET.value:
        raise HTTPException(status_code=404, detail="Image not found")
    try:
        return _image_response(storage.read_bytes(image.storage_key))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Image not found") from exc


@router.get("/campaigns/{campaign_id}/bill/redacted")
def get_redacted_bill(
    campaign_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or not _can_access(campaign, user):
        raise HTTPException(status_code=404, detail="Not found")
    if campaign.bill is None:
        raise HTTPException(status_code=404, detail="No bill uploaded")
    try:
        return _image_response(storage.read_bytes(campaign.bill.storage_key_redacted))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Bill not found") from exc
