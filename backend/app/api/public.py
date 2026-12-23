from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import new_reference
from app.db.session import get_db
from app.models import (
    Campaign,
    CampaignImage,
    CampaignStatus,
    ImageKind,
    SandboxPayment,
)
from app.schemas import DonorUpdateOut, PaymentIn, PaymentOut, PublicCampaignCard, PublicCampaignOut
from app.serializers import raised_amount, update_out
from app.services import storage
from app.services.audit import log_audit

router = APIRouter(prefix="/api/public", tags=["public"])


def _approved(db: Session, slug: str) -> Campaign:
    campaign = (
        db.query(Campaign)
        .filter(Campaign.slug == slug, Campaign.status == CampaignStatus.APPROVED.value)
        .first()
    )
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign


def _public_image_url(campaign: Campaign, img: CampaignImage) -> str:
    return f"/api/public/campaigns/{campaign.slug}/images/{img.id}"


def _card(campaign: Campaign, db: Session) -> dict:
    pets = [i for i in campaign.images if i.kind == ImageKind.PET.value]
    return {
        "slug": campaign.slug,
        "pet_name": campaign.pet_name,
        "species": campaign.species,
        "breed": campaign.breed,
        "goal_rm": campaign.goal_rm,
        "bill_total_rm": campaign.bill_total_rm,
        "raised_rm": raised_amount(db, campaign.id),
        "cover_image_url": _public_image_url(campaign, pets[0]) if pets else None,
        "created_at": campaign.created_at,
    }


@router.get("/campaigns", response_model=list[PublicCampaignCard])
def list_public_campaigns(db: Session = Depends(get_db)) -> list[dict]:
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.status == CampaignStatus.APPROVED.value)
        .order_by(Campaign.public_at.desc().nullslast(), Campaign.id.desc())
        .all()
    )
    return [_card(c, db) for c in campaigns]


@router.get("/campaigns/{slug}", response_model=PublicCampaignOut)
def get_public_campaign(slug: str, db: Session = Depends(get_db)) -> dict:
    campaign = _approved(db, slug)
    raised = raised_amount(db, campaign.id)
    goal = campaign.goal_rm or 0.0
    progress = round(min(100.0, (raised / goal) * 100.0), 1) if goal > 0 else 0.0
    bill = campaign.bill
    items = []
    if bill is not None:
        raw_items = bill.corrected_items if bill.corrected_items is not None else (bill.ocr_items or [])
        items = [
            {"description": str(i.get("description", "")), "amount_rm": float(i.get("amount", 0))}
            for i in raw_items
        ]
    pets = [i for i in campaign.images if i.kind == ImageKind.PET.value]
    rescuer_name = (campaign.rescuer.name.split()[0] if campaign.rescuer else "Rescuer")
    return {
        "slug": campaign.slug,
        "pet_name": campaign.pet_name,
        "species": campaign.species,
        "breed": campaign.breed,
        "pet_age": campaign.pet_age,
        "story": campaign.story,
        "vet_clinic": campaign.vet_clinic,
        "rescuer_name": rescuer_name,
        "goal_rm": campaign.goal_rm,
        "bill_total_rm": campaign.bill_total_rm,
        "raised_rm": raised,
        "progress_pct": progress,
        "cost_breakdown": items,
        "image_urls": [_public_image_url(campaign, i) for i in pets],
        "bill_image_url": (
            f"/api/public/campaigns/{campaign.slug}/bill-image" if campaign.bill else None
        ),
        "updates": [update_out(u) for u in campaign.updates],
        "public_at": campaign.public_at,
        "sandbox_payments": get_settings().sandbox_payments,
    }


@router.get("/campaigns/{slug}/updates", response_model=list[DonorUpdateOut])
def public_updates(slug: str, db: Session = Depends(get_db)) -> list[dict]:
    campaign = _approved(db, slug)
    return [update_out(u) for u in campaign.updates]


@router.post("/campaigns/{slug}/donate", response_model=PaymentOut, status_code=201)
def sandbox_donate(slug: str, payload: PaymentIn, db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    campaign = _approved(db, slug)
    if not settings.sandbox_payments:
        raise HTTPException(status_code=503, detail="Payments are not enabled")
    if payload.amount_rm > settings.sandbox_max_donation_rm:
        raise HTTPException(
            status_code=422,
            detail=f"Sandbox donations are capped at RM {settings.sandbox_max_donation_rm:.0f}",
        )
    donor = payload.donor_name.strip() or "Anonymous"
    payment = SandboxPayment(
        campaign_id=campaign.id,
        donor_name=donor[:120],
        amount_rm=round(payload.amount_rm, 2),
        reference=new_reference("SBX"),
        status="sandbox_completed",
    )
    db.add(payment)
    db.flush()
    log_audit(
        db,
        None,
        "sandbox_payment_recorded",
        "campaign",
        campaign.id,
        {
            "payment_id": payment.id,
            "amount_rm": payment.amount_rm,
            "reference": payment.reference,
            "sandbox": True,
        },
    )
    db.commit()
    db.refresh(payment)
    return {
        "id": payment.id,
        "donor_name": payment.donor_name,
        "amount_rm": payment.amount_rm,
        "reference": payment.reference,
        "status": payment.status,
        "sandbox": True,
        "message": "Sandbox payment recorded. No real money was transferred.",
        "created_at": payment.created_at,
        "raised_rm": raised_amount(db, campaign.id),
    }


@router.get("/campaigns/{slug}/images/{image_id}")
def public_pet_image(slug: str, image_id: int, db: Session = Depends(get_db)) -> Response:
    campaign = _approved(db, slug)
    image = db.get(CampaignImage, image_id)
    if image is None or image.campaign_id != campaign.id or image.kind != ImageKind.PET.value:
        raise HTTPException(status_code=404, detail="Image not found")
    try:
        data = storage.read_bytes(image.storage_key)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="Image not found") from exc
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/campaigns/{slug}/bill-image")
def public_bill_image(slug: str, db: Session = Depends(get_db)) -> Response:
    campaign = _approved(db, slug)
    if campaign.bill is None:
        raise HTTPException(status_code=404, detail="No bill")
    try:
        data = storage.read_bytes(campaign.bill.storage_key_redacted)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="No bill") from exc
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
