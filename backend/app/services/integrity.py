"""Integrity checks.

These checks produce findings for a human reviewer. They never approve, reject
or block a campaign on their own.
"""

from __future__ import annotations

import io
import logging
from functools import lru_cache

from pawproof_ml.features import extract_features, tamper_heuristic
from pawproof_ml.hashing import hamming_distance, signature_correlation
from pawproof_ml.tamper_model import load_model, predict_tamper_probability
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Campaign, CampaignImage, IntegrityFinding, RiskLevel
from app.services import storage
from app.services.audit import log_audit

logger = logging.getLogger(__name__)


@lru_cache
def _tamper_model():
    return load_model()


def _add_finding(
    db: Session,
    campaign: Campaign,
    check_type: str,
    severity: str,
    message: str,
    details: dict | None = None,
) -> None:
    db.add(
        IntegrityFinding(
            campaign_id=campaign.id,
            check_type=check_type,
            severity=severity,
            message=message,
            details=details or {},
        )
    )


def _bill_totals(campaign: Campaign) -> tuple[list[dict], float | None]:
    bill = campaign.bill
    if bill is None:
        return [], None
    items = bill.corrected_items if bill.corrected_items is not None else (bill.ocr_items or [])
    total = (
        bill.corrected_total_rm
        if bill.corrected_total_rm is not None
        else bill.ocr_total_rm
    )
    return list(items or []), total


def run_integrity_checks(db: Session, campaign: Campaign) -> list[IntegrityFinding]:
    settings = get_settings()
    # Replace previous automatic findings on re-run.
    db.query(IntegrityFinding).filter(IntegrityFinding.campaign_id == campaign.id).delete()
    db.flush()

    items, total = _bill_totals(campaign)
    item_sum = round(sum(float(i.get("amount", 0)) for i in items), 2)
    if not items or total is None:
        _add_finding(
            db,
            campaign,
            "bill_incomplete",
            "info",
            "The bill could not be fully read automatically. Check the bill image and confirmed totals manually.",
            {"items_found": len(items), "stated_total": total},
        )
    elif abs(item_sum - float(total)) > settings.totals_tolerance_rm:
        _add_finding(
            db,
            campaign,
            "totals_mismatch",
            "high",
            f"Line items add up to RM {item_sum:.2f} but the bill total is RM {float(total):.2f}.",
            {"item_sum_rm": item_sum, "stated_total_rm": float(total), "items": items},
        )

    if campaign.goal_rm is not None and total is not None:
        if campaign.goal_rm + settings.totals_tolerance_rm < float(total):
            _add_finding(
                db,
                campaign,
                "goal_below_bill",
                "medium",
                f"The fundraising goal (RM {campaign.goal_rm:.2f}) is lower than the bill total (RM {float(total):.2f}).",
                {"goal_rm": campaign.goal_rm, "bill_total_rm": float(total)},
            )
        elif campaign.goal_rm > float(total) * 2 and float(total) > 0:
            _add_finding(
                db,
                campaign,
                "goal_above_bill",
                "low",
                f"The fundraising goal (RM {campaign.goal_rm:.2f}) is more than twice the bill total (RM {float(total):.2f}).",
                {"goal_rm": campaign.goal_rm, "bill_total_rm": float(total)},
            )

    # Image reuse and duplicate checks across all uploaded images.
    images = db.query(CampaignImage).order_by(CampaignImage.id.asc()).all()
    reported_pairs: set[tuple[int, int]] = set()
    for img in images:
        if img.campaign_id != campaign.id:
            continue
        for other in images:
            if other.id == img.id:
                continue
            pair = (min(img.id, other.id), max(img.id, other.id))
            if pair in reported_pairs:
                continue
            if img.sha256 and img.sha256 == other.sha256:
                reported_pairs.add(pair)
                other_campaign = db.get(Campaign, other.campaign_id)
                _add_finding(
                    db,
                    campaign,
                    "reused_image",
                    "high",
                    "This image is identical to another image already uploaded"
                    + (f" (campaign #{other.campaign_id})." if other.campaign_id != campaign.id else " in this campaign."),
                    {
                        "image_id": img.id,
                        "other_image_id": other.id,
                        "other_campaign_id": other.campaign_id,
                        "other_campaign_slug": other_campaign.slug if other_campaign else None,
                        "match": "exact",
                    },
                )
                continue
            distance = hamming_distance(img.phash, other.phash)
            similarity = signature_correlation(img.signature, other.signature)
            ratio_a = (img.width / img.height) if img.height else 0.0
            ratio_b = (other.width / other.height) if other.height else 0.0
            ratio_diff = abs(ratio_a - ratio_b)
            if (
                similarity >= settings.visual_similarity_threshold
                and ratio_diff <= settings.aspect_ratio_tolerance
            ):
                reported_pairs.add(pair)
                other_campaign = db.get(Campaign, other.campaign_id)
                _add_finding(
                    db,
                    campaign,
                    "near_duplicate_image",
                    "medium",
                    f"Image looks very similar to another uploaded image (similarity {similarity:.2f}).",
                    {
                        "image_id": img.id,
                        "other_image_id": other.id,
                        "other_campaign_id": other.campaign_id,
                        "other_campaign_slug": other_campaign.slug if other_campaign else None,
                        "similarity": round(similarity, 4),
                        "threshold": settings.visual_similarity_threshold,
                        "dhash_distance": distance,
                        "match": "near_duplicate",
                    },
                )

        # Editing signals (heuristic + optional model), triage only.
        # The tamper model was trained on synthetic bills, so only apply it to bills.
        if img.kind != "bill":
            continue
        try:
            raw = storage.read_bytes(img.storage_key)
            with Image.open(io.BytesIO(raw)) as pil_img:
                feats = extract_features(pil_img, pil_img.info.get("exif", b""))
            heuristic_flag, reasons = tamper_heuristic(feats)
            model = _tamper_model()
            prob = predict_tamper_probability(model, feats)
            model_flag = prob is not None and prob >= settings.tamper_model_threshold
            signals = img.upload_signals or {}
            software_tag = signals.get("exif_software")
            upload_flag = bool(software_tag)
            if heuristic_flag or model_flag or upload_flag:
                all_reasons = list(reasons)
                if upload_flag:
                    all_reasons.append(
                        f"Original upload's EXIF contained an editing-software tag: {software_tag}"
                    )
                if model_flag and prob is not None:
                    all_reasons.append(f"Editing-signal model scored {prob:.2f}")
                _add_finding(
                    db,
                    campaign,
                    "editing_signal",
                    "medium",
                    "Image shows possible editing/re-saving signals. This is only a prompt to inspect it closely.",
                    {
                        "image_id": img.id,
                        "reasons": all_reasons,
                        "heuristic_flagged": heuristic_flag,
                        "model_probability": round(prob, 4) if prob is not None else None,
                        "model_available": model is not None,
                        "exif_software_tag": software_tag,
                        "had_exif": bool(signals.get("had_exif")),
                    },
                )
        except Exception as exc:
            logger.warning("Could not inspect image %s for editing signals: %s", img.id, exc)

    db.flush()
    findings = (
        db.query(IntegrityFinding)
        .filter(IntegrityFinding.campaign_id == campaign.id)
        .all()
    )
    severities = {f.severity for f in findings}
    if "high" in severities:
        campaign.risk_level = RiskLevel.HIGH.value
    elif "medium" in severities:
        campaign.risk_level = RiskLevel.MEDIUM.value
    elif findings:
        campaign.risk_level = RiskLevel.LOW.value
    else:
        campaign.risk_level = RiskLevel.NONE.value

    log_audit(
        db,
        None,
        "integrity_checks_run",
        "campaign",
        campaign.id,
        {
            "findings": len(findings),
            "risk_level": campaign.risk_level,
            "check_types": sorted({f.check_type for f in findings}),
        },
    )
    db.commit()
    return findings
