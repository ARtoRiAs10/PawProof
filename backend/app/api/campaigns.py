from __future__ import annotations

import re
import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models import (
    Bill,
    Campaign,
    CampaignImage,
    CampaignStatus,
    DonorUpdate,
    ImageKind,
    User,
    UserRole,
)
from app.schemas import (
    BillOut,
    BillUpdateIn,
    CampaignCreateIn,
    CampaignOut,
    CampaignUpdateIn,
    DonorUpdateIn,
    DonorUpdateOut,
    FindingOut,
    ImageOut,
)
from app.serializers import bill_out, campaign_out, image_out, update_out
from app.services import ocr, redaction, storage
from app.services.audit import log_audit
from app.services.images import ImageValidationError, process_upload
from app.services.integrity import run_integrity_checks

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])

EDITABLE_STATUSES = {CampaignStatus.DRAFT.value, CampaignStatus.NEEDS_INFO.value}


def _slugify(text: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (text or "campaign").lower()).strip("-") or "campaign"
    return base[:120]


def _unique_slug(db: Session, pet_name: str) -> str:
    base = _slugify(pet_name)
    for _ in range(10):
        candidate = f"{base}-{secrets.token_hex(3)}"
        if not db.query(Campaign).filter(Campaign.slug == candidate).first():
            return candidate
    return f"{base}-{secrets.token_hex(6)}"


def _visible_campaign(db: Session, campaign_id: int, user: User, *, editable: bool = False) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    is_owner = campaign.rescuer_id == user.id
    is_staff = user.role in (UserRole.REVIEWER.value, UserRole.ADMIN.value)
    if editable:
        if not is_owner:
            raise HTTPException(status_code=403, detail="Only the campaign owner can edit this")
        if campaign.status not in EDITABLE_STATUSES:
            raise HTTPException(status_code=409, detail="Campaign can no longer be edited")
    elif not (is_owner or is_staff):
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


@router.post("", response_model=CampaignOut, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    campaign = Campaign(
        rescuer_id=user.id,
        slug=_unique_slug(db, payload.pet_name),
        pet_name=payload.pet_name.strip(),
        species=payload.species.strip(),
        breed=payload.breed.strip(),
        pet_age=payload.pet_age.strip(),
        story=payload.story.strip(),
        vet_clinic=payload.vet_clinic.strip(),
        goal_rm=payload.goal_rm,
    )
    db.add(campaign)
    db.flush()
    log_audit(db, user.id, "campaign_created", "campaign", campaign.id)
    db.commit()
    db.refresh(campaign)
    return campaign_out(campaign, db)


@router.get("", response_model=list[CampaignOut])
def list_campaigns(
    status_filter: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    q = db.query(Campaign)
    if user.role not in (UserRole.REVIEWER.value, UserRole.ADMIN.value):
        q = q.filter(Campaign.rescuer_id == user.id)
    if status_filter:
        q = q.filter(Campaign.status == status_filter)
    campaigns = q.order_by(Campaign.created_at.desc()).all()
    return [campaign_out(c, db, include_findings=False) for c in campaigns]


@router.get("/{campaign_id}", response_model=CampaignOut)
def get_campaign(
    campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user)
    return campaign_out(campaign, db)


@router.patch("/{campaign_id}", response_model=CampaignOut)
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user, editable=True)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(campaign, key, value)
    log_audit(db, user.id, "campaign_updated", "campaign", campaign.id, {"fields": sorted(data)})
    db.commit()
    db.refresh(campaign)
    return campaign_out(campaign, db)


async def _read_upload(file: UploadFile) -> bytes:
    settings = get_settings()
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File is too large")
    return data


@router.post("/{campaign_id}/images", response_model=ImageOut, status_code=status.HTTP_201_CREATED)
async def upload_pet_image(
    campaign_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user, editable=True)
    settings = get_settings()
    existing = (
        db.query(CampaignImage)
        .filter(CampaignImage.campaign_id == campaign.id, CampaignImage.kind == ImageKind.PET.value)
        .count()
    )
    if existing >= settings.max_images_per_campaign:
        raise HTTPException(
            status_code=409,
            detail=f"At most {settings.max_images_per_campaign} pet photos per campaign",
        )
    data = await _read_upload(file)
    try:
        processed = process_upload(data)
    except ImageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    key = f"campaigns/{campaign.id}/{secrets.token_hex(12)}.jpg"
    storage.save_bytes(key, processed["data"])
    image = CampaignImage(
        campaign_id=campaign.id,
        kind=ImageKind.PET.value,
        storage_key=key,
        original_filename=(file.filename or "")[:200],
        mime=processed["mime"],
        width=processed["width"],
        height=processed["height"],
        byte_size=len(processed["data"]),
        sha256=processed["sha256"],
        phash=processed["phash"],
        signature=processed["signature"],
        upload_signals=processed["upload_signals"],
    )
    db.add(image)
    db.flush()
    log_audit(db, user.id, "pet_image_uploaded", "campaign", campaign.id, {"image_id": image.id})
    db.commit()
    db.refresh(image)
    return image_out(campaign, image)


@router.post("/{campaign_id}/bill", response_model=BillOut, status_code=status.HTTP_201_CREATED)
async def upload_bill(
    campaign_id: int,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user, editable=True)
    data = await _read_upload(file)
    try:
        processed = process_upload(data)
    except ImageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    clean_bytes = processed["data"]
    try:
        redacted_bytes, redacted_fields = redaction.redact_bill(clean_bytes)
    except Exception:
        # Safe fallback if targeted redaction fails: never expose an unredacted bill.
        redacted_bytes, redacted_fields = redaction.fully_redact(clean_bytes)
    ocr_result = ocr.run_ocr(clean_bytes)

    key_original = f"campaigns/{campaign.id}/bill-original-{secrets.token_hex(8)}.jpg"
    key_redacted = f"campaigns/{campaign.id}/bill-redacted-{secrets.token_hex(8)}.jpg"
    storage.save_bytes(key_original, clean_bytes)
    storage.save_bytes(key_redacted, redacted_bytes)

    old_bill = campaign.bill
    if old_bill is not None:
        storage.delete(old_bill.storage_key_original)
        storage.delete(old_bill.storage_key_redacted)
        bill = old_bill
        bill.storage_key_original = key_original
        bill.storage_key_redacted = key_redacted
    else:
        bill = Bill(campaign_id=campaign.id)
        db.add(bill)
    bill.storage_key_original = key_original
    bill.storage_key_redacted = key_redacted
    bill.ocr_text = ocr_result["text"]
    bill.ocr_items = ocr_result["items"]
    bill.ocr_total_rm = ocr_result["total"]
    bill.ocr_confidence = ocr_result["confidence"]
    bill.corrected_items = None
    bill.corrected_total_rm = None
    bill.confirmed = False
    bill.redacted_fields = redacted_fields

    # Track the bill as an image so reuse checks cover bills too.
    bill_image = (
        db.query(CampaignImage)
        .filter(CampaignImage.campaign_id == campaign.id, CampaignImage.kind == ImageKind.BILL.value)
        .first()
    )
    if bill_image is None:
        bill_image = CampaignImage(campaign_id=campaign.id, kind=ImageKind.BILL.value)
        db.add(bill_image)
    else:
        storage.delete(bill_image.storage_key)
    bill_image.storage_key = key_original
    bill_image.original_filename = (file.filename or "")[:200]
    bill_image.mime = processed["mime"]
    bill_image.width = processed["width"]
    bill_image.height = processed["height"]
    bill_image.byte_size = len(clean_bytes)
    bill_image.sha256 = processed["sha256"]
    bill_image.phash = processed["phash"]
    bill_image.signature = processed["signature"]
    bill_image.upload_signals = processed["upload_signals"]

    campaign.bill_total_rm = ocr_result["total"]
    db.flush()
    log_audit(
        db,
        user.id,
        "bill_uploaded",
        "campaign",
        campaign.id,
        {"ocr_items": len(ocr_result["items"]), "redacted_fields": redacted_fields},
    )
    db.commit()
    db.refresh(bill)
    return bill_out(bill, campaign.id)


@router.get("/{campaign_id}/bill", response_model=BillOut)
def get_bill(
    campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user)
    if campaign.bill is None:
        raise HTTPException(status_code=404, detail="No bill uploaded yet")
    return bill_out(campaign.bill, campaign.id)


@router.patch("/{campaign_id}/bill", response_model=BillOut)
def update_bill(
    campaign_id: int,
    payload: BillUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user, editable=True)
    bill = campaign.bill
    if bill is None:
        raise HTTPException(status_code=404, detail="Upload a bill before correcting it")
    if payload.confirmed and not payload.corrected_items and payload.corrected_total_rm is None:
        raise HTTPException(status_code=422, detail="Add the bill items and total before confirming")
    bill.corrected_items = payload.corrected_items
    total = payload.corrected_total_rm
    if total is None and payload.corrected_items:
        total = round(sum(float(i["amount"]) for i in payload.corrected_items), 2)
    bill.corrected_total_rm = total
    bill.confirmed = payload.confirmed
    campaign.bill_total_rm = total
    log_audit(
        db,
        user.id,
        "bill_corrected",
        "campaign",
        campaign.id,
        {"confirmed": payload.confirmed, "items": len(payload.corrected_items), "total_rm": total},
    )
    db.commit()
    db.refresh(bill)
    return bill_out(bill, campaign.id)


@router.post("/{campaign_id}/submit", response_model=CampaignOut)
def submit_campaign(
    campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user, editable=True)
    errors: list[str] = []
    if len(campaign.pet_name.strip()) < 2:
        errors.append("Pet name is required")
    if not campaign.species.strip():
        errors.append("Species is required")
    if len(campaign.story.strip()) < 40:
        errors.append("Story must be at least 40 characters")
    if campaign.goal_rm is None or campaign.goal_rm <= 0:
        errors.append("Goal must be greater than RM 0")
    pet_images = [i for i in campaign.images if i.kind == ImageKind.PET.value]
    if not pet_images:
        errors.append("Add at least one pet photo")
    if campaign.bill is None:
        errors.append("Upload the vet bill")
    elif not campaign.bill.confirmed:
        errors.append("Review and confirm the bill details before submitting")
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))

    campaign.status = CampaignStatus.SUBMITTED.value
    campaign.submitted_at = datetime.now(UTC)
    campaign.decided_at = None
    db.flush()
    run_integrity_checks(db, campaign)
    log_audit(db, user.id, "campaign_submitted", "campaign", campaign.id)
    db.commit()
    db.refresh(campaign)
    return campaign_out(campaign, db)


@router.get("/{campaign_id}/findings", response_model=list[FindingOut])
def get_findings(
    campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list:
    campaign = _visible_campaign(db, campaign_id, user)
    return campaign.findings


@router.get("/{campaign_id}/updates", response_model=list[DonorUpdateOut])
def list_updates(
    campaign_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict]:
    campaign = _visible_campaign(db, campaign_id, user)
    return [update_out(u) for u in campaign.updates]


@router.post("/{campaign_id}/updates", response_model=DonorUpdateOut, status_code=status.HTTP_201_CREATED)
def post_update(
    campaign_id: int,
    payload: DonorUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    campaign = _visible_campaign(db, campaign_id, user)
    if campaign.rescuer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the rescuer can post updates")
    update = DonorUpdate(campaign_id=campaign.id, author_id=user.id, body=payload.body.strip())
    db.add(update)
    db.flush()
    log_audit(db, user.id, "donor_update_posted", "campaign", campaign.id, {"update_id": update.id})
    db.commit()
    db.refresh(update)
    return update_out(update)
