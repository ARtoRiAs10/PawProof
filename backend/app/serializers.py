from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Bill,
    Campaign,
    CampaignImage,
    DonorUpdate,
    ReviewAction,
    SandboxPayment,
)


def raised_amount(db: Session, campaign_id: int) -> float:
    total = (
        db.query(func.coalesce(func.sum(SandboxPayment.amount_rm), 0.0))
        .filter(SandboxPayment.campaign_id == campaign_id)
        .scalar()
    )
    return round(float(total or 0.0), 2)


def image_out(campaign: Campaign, img: CampaignImage) -> dict:
    if img.kind == "bill":
        url = f"/api/files/campaigns/{campaign.id}/bill/redacted"
    else:
        url = f"/api/files/campaigns/{campaign.id}/pet/{img.id}"
    return {
        "id": img.id,
        "kind": img.kind,
        "width": img.width,
        "height": img.height,
        "mime": img.mime,
        "url": url,
    }


def bill_out(bill: Bill, campaign_id: int) -> dict:
    return {
        "id": bill.id,
        "ocr_text": bill.ocr_text,
        "ocr_items": bill.ocr_items or [],
        "ocr_total_rm": bill.ocr_total_rm,
        "ocr_confidence": bill.ocr_confidence,
        "corrected_items": bill.corrected_items,
        "corrected_total_rm": bill.corrected_total_rm,
        "confirmed": bill.confirmed,
        "redacted_fields": bill.redacted_fields or [],
        "redacted_image_url": f"/api/files/campaigns/{campaign_id}/bill/redacted",
    }


def campaign_out(
    campaign: Campaign,
    db: Session | None = None,
    *,
    include_findings: bool = True,
    include_bill: bool = True,
    include_rescuer: bool = False,
) -> dict:
    data = {
        "id": campaign.id,
        "rescuer_id": campaign.rescuer_id,
        "rescuer_name": campaign.rescuer.name if include_rescuer and campaign.rescuer else None,
        "slug": campaign.slug,
        "pet_name": campaign.pet_name,
        "species": campaign.species,
        "breed": campaign.breed,
        "pet_age": campaign.pet_age,
        "story": campaign.story,
        "vet_clinic": campaign.vet_clinic,
        "goal_rm": campaign.goal_rm,
        "bill_total_rm": campaign.bill_total_rm,
        "status": campaign.status,
        "risk_level": campaign.risk_level,
        "created_at": campaign.created_at,
        "updated_at": campaign.updated_at,
        "submitted_at": campaign.submitted_at,
        "decided_at": campaign.decided_at,
        "public_at": campaign.public_at,
        "images": [image_out(campaign, img) for img in campaign.images if img.kind == "pet"],
        "bill": bill_out(campaign.bill, campaign.id) if include_bill and campaign.bill else None,
        "findings": [],
        "raised_rm": raised_amount(db, campaign.id) if db is not None else 0.0,
    }
    if include_findings:
        data["findings"] = [
            {
                "id": f.id,
                "check_type": f.check_type,
                "severity": f.severity,
                "message": f.message,
                "details": f.details or {},
                "created_at": f.created_at,
            }
            for f in campaign.findings
        ]
    return data


def review_detail_out(campaign: Campaign, db: Session) -> dict:
    data = campaign_out(campaign, db, include_findings=True, include_bill=True, include_rescuer=True)
    actions = (
        db.query(ReviewAction)
        .filter(ReviewAction.campaign_id == campaign.id)
        .order_by(ReviewAction.created_at.asc())
        .all()
    )
    data["review_actions"] = [
        {
            "id": a.id,
            "campaign_id": a.campaign_id,
            "reviewer_id": a.reviewer_id,
            "reviewer_name": a.reviewer.name if a.reviewer else None,
            "action": a.action,
            "reason": a.reason,
            "created_at": a.created_at,
        }
        for a in actions
    ]
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.entity_type == "campaign", AuditLog.entity_id == campaign.id)
        .order_by(AuditLog.created_at.asc())
        .all()
    )
    data["audit_logs"] = [
        {
            "id": log.id,
            "actor_id": log.actor_id,
            "action": log.action,
            "details": log.details or {},
            "created_at": log.created_at,
        }
        for log in logs
    ]
    return data


def update_out(update: DonorUpdate) -> dict:
    return {
        "id": update.id,
        "body": update.body,
        "author_name": update.author.name if update.author else "Rescuer",
        "created_at": update.created_at,
    }
