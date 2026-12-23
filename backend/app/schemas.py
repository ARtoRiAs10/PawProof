from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: str
    created_at: datetime


class RoleUpdateIn(BaseModel):
    role: Literal["rescuer", "reviewer", "admin"]


# ---------- Campaigns ----------
class CampaignCreateIn(BaseModel):
    pet_name: str = Field(default="", max_length=80)
    species: str = Field(default="", max_length=40)
    breed: str = Field(default="", max_length=80)
    pet_age: str = Field(default="", max_length=40)
    story: str = Field(default="", max_length=8000)
    vet_clinic: str = Field(default="", max_length=120)
    goal_rm: float | None = Field(default=None, ge=0, le=1_000_000)


class CampaignUpdateIn(BaseModel):
    pet_name: str | None = Field(default=None, max_length=80)
    species: str | None = Field(default=None, max_length=40)
    breed: str | None = Field(default=None, max_length=80)
    pet_age: str | None = Field(default=None, max_length=40)
    story: str | None = Field(default=None, max_length=8000)
    vet_clinic: str | None = Field(default=None, max_length=120)
    goal_rm: float | None = Field(default=None, ge=0, le=1_000_000)


class ImageOut(BaseModel):
    id: int
    kind: str
    width: int
    height: int
    mime: str
    url: str


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    check_type: str
    severity: str
    message: str
    details: dict
    created_at: datetime


class BillOut(BaseModel):
    id: int
    ocr_text: str
    ocr_items: list[dict]
    ocr_total_rm: float | None
    ocr_confidence: float | None
    corrected_items: list[dict] | None
    corrected_total_rm: float | None
    confirmed: bool
    redacted_fields: list[str]
    redacted_image_url: str


class CampaignOut(BaseModel):
    id: int
    rescuer_id: int
    rescuer_name: str | None = None
    slug: str
    pet_name: str
    species: str
    breed: str
    pet_age: str
    story: str
    vet_clinic: str
    goal_rm: float | None
    bill_total_rm: float | None
    status: str
    risk_level: str
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    decided_at: datetime | None
    public_at: datetime | None
    images: list[ImageOut] = []
    bill: BillOut | None = None
    findings: list[FindingOut] = []
    raised_rm: float = 0.0


class BillUpdateIn(BaseModel):
    corrected_items: list[dict] = Field(default_factory=list)
    corrected_total_rm: float | None = Field(default=None, ge=0, le=1_000_000)
    confirmed: bool = False

    @field_validator("corrected_items")
    @classmethod
    def validate_items(cls, items: list[dict]) -> list[dict]:
        cleaned = []
        for item in items:
            description = str(item.get("description", "")).strip()
            try:
                amount = float(item.get("amount", 0))
            except (TypeError, ValueError) as exc:
                raise ValueError("Each item needs a numeric amount") from exc
            if not description:
                raise ValueError("Each item needs a description")
            if amount < 0 or amount > 1_000_000:
                raise ValueError("Amounts must be between 0 and 1,000,000")
            cleaned.append({"description": description[:200], "amount": round(amount, 2)})
        return cleaned


# ---------- Review ----------
class DecisionIn(BaseModel):
    action: Literal["approve", "reject", "request_info"]
    reason: str = Field(default="", max_length=2000)


class ReviewActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    campaign_id: int
    reviewer_id: int
    reviewer_name: str | None = None
    action: str
    reason: str
    created_at: datetime


class ReviewDetailOut(CampaignOut):
    review_actions: list[ReviewActionOut] = []
    audit_logs: list[dict] = []


# ---------- Updates & payments ----------
class DonorUpdateIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class DonorUpdateOut(BaseModel):
    id: int
    body: str
    author_name: str
    created_at: datetime


class PaymentIn(BaseModel):
    amount_rm: float = Field(gt=0, le=50000)
    donor_name: str = Field(default="Anonymous", max_length=120)


class PaymentOut(BaseModel):
    id: int
    donor_name: str
    amount_rm: float
    reference: str
    status: str
    sandbox: bool = True
    message: str
    created_at: datetime
    raised_rm: float


# ---------- Public ----------
class PublicCampaignCard(BaseModel):
    slug: str
    pet_name: str
    species: str
    breed: str
    goal_rm: float | None
    bill_total_rm: float | None
    raised_rm: float
    cover_image_url: str | None
    created_at: datetime


class CostItem(BaseModel):
    description: str
    amount_rm: float


class PublicCampaignOut(BaseModel):
    slug: str
    pet_name: str
    species: str
    breed: str
    pet_age: str
    story: str
    vet_clinic: str
    rescuer_name: str
    goal_rm: float | None
    bill_total_rm: float | None
    raised_rm: float
    progress_pct: float
    cost_breakdown: list[CostItem]
    image_urls: list[str]
    bill_image_url: str | None
    updates: list[DonorUpdateOut]
    public_at: datetime | None
    sandbox_payments: bool = True


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: int | None
    details: dict
    created_at: datetime
