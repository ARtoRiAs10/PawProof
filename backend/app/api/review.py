from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.core.deps import require_reviewer
from app.db.session import get_db
from app.models import Campaign, CampaignStatus, User
from app.schemas import CampaignOut, DecisionIn, ReviewDetailOut
from app.serializers import campaign_out, review_detail_out
from app.services.audit import log_audit

router = APIRouter(prefix="/api/review", tags=["review"])

RISK_SORT = case(
    (Campaign.risk_level == "high", 0),
    (Campaign.risk_level == "medium", 1),
    (Campaign.risk_level == "low", 2),
    else_=3,
)


@router.get("/queue", response_model=list[CampaignOut])
def review_queue(
    user: User = Depends(require_reviewer), db: Session = Depends(get_db)
) -> list[dict]:
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.status == CampaignStatus.SUBMITTED.value)
        .order_by(RISK_SORT, Campaign.submitted_at.asc())
        .all()
    )
    return [
        campaign_out(c, db, include_findings=True, include_bill=True, include_rescuer=True)
        for c in campaigns
    ]


@router.get("/campaigns/{campaign_id}", response_model=ReviewDetailOut)
def review_detail(
    campaign_id: int,
    user: User = Depends(require_reviewer),
    db: Session = Depends(get_db),
) -> dict:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.status == CampaignStatus.DRAFT.value:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return review_detail_out(campaign, db)


@router.post("/campaigns/{campaign_id}/decision", response_model=ReviewDetailOut)
def decide(
    campaign_id: int,
    payload: DecisionIn,
    user: User = Depends(require_reviewer),
    db: Session = Depends(get_db),
) -> dict:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    if campaign.status != CampaignStatus.SUBMITTED.value:
        raise HTTPException(status_code=409, detail="Only submitted campaigns can be reviewed")
    reason = payload.reason.strip()
    if payload.action in ("reject", "request_info") and len(reason) < 3:
        raise HTTPException(status_code=422, detail="A reason is required for this action")

    now = datetime.now(UTC)
    status_map = {
        "approve": CampaignStatus.APPROVED.value,
        "reject": CampaignStatus.REJECTED.value,
        "request_info": CampaignStatus.NEEDS_INFO.value,
    }
    campaign.status = status_map[payload.action]
    if payload.action == "approve":
        campaign.decided_at = now
        campaign.public_at = now
    elif payload.action == "reject":
        campaign.decided_at = now
    from app.models import ReviewAction

    action = ReviewAction(
        campaign_id=campaign.id, reviewer_id=user.id, action=payload.action, reason=reason
    )
    db.add(action)
    log_audit(
        db,
        user.id,
        f"review_{payload.action}",
        "campaign",
        campaign.id,
        {"action": payload.action, "reason": reason},
    )
    db.commit()
    db.refresh(campaign)
    return review_detail_out(campaign, db)
