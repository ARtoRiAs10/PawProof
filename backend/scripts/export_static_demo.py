"""Export seeded demo campaigns into the static GitHub Pages showcase bundle.

Usage (from backend/, after scripts/seed.py):
    .venv/bin/python scripts/export_static_demo.py

Writes:
    frontend/src/data/staticDemo.json
    frontend/public/static-demo/media/*.jpg

The static site is a browser-only showcase: all API calls are simulated in
localStorage by frontend/src/lib/staticDemo.ts. No real backend runs on GitHub Pages.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AuditLog,
    Bill,
    Campaign,
    CampaignImage,
    DonorUpdate,
    ReviewAction,
    SandboxPayment,
    User,
)
from app.services import storage  # noqa: E402

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
FRONTEND_DATA = REPO_ROOT / "frontend" / "src" / "data" / "staticDemo.json"
MEDIA_OUT = REPO_ROOT / "frontend" / "public" / "static-demo" / "media"


def iso(dt):
    return dt.isoformat() if dt is not None else None


def main() -> None:
    db = SessionLocal()
    try:
        users = db.query(User).order_by(User.id).all()
        campaigns = db.query(Campaign).filter(Campaign.id <= 4).order_by(Campaign.id).all()
        if len(campaigns) < 4:
            raise RuntimeError("Seed the database first (scripts/seed.py)")

        MEDIA_OUT.mkdir(parents=True, exist_ok=True)
        for old in MEDIA_OUT.glob("*.jpg"):
            old.unlink()

        # Copy generic demo upload assets used when a visitor tries the form.
        demo_dir = REPO_ROOT / "frontend" / "public" / "demo"
        for name in ("pet-demo.jpg", "bill-demo.jpg"):
            src = demo_dir / name
            if src.exists():
                shutil.copyfile(src, MEDIA_OUT / name)

        next_ids = {
            "campaign": max(c.id for c in campaigns) + 1,
            "image": 1000,
            "bill": 1000,
            "finding": 1000,
            "review": 1000,
            "audit": 1000,
            "update": 1000,
            "payment": 1000,
        }

        campaigns_out = []
        for c in campaigns:
            images_out = []
            for img in c.images:
                if img.kind == "pet":
                    filename = f"{c.slug}-pet-{img.id}.jpg"
                else:
                    filename = f"{c.slug}-bill-source-{img.id}.jpg"
                try:
                    data = storage.read_bytes(img.storage_key)
                    (MEDIA_OUT / filename).write_bytes(data)
                except Exception as exc:
                    print(f"warning: could not copy {img.storage_key}: {exc}", file=sys.stderr)
                    continue
                images_out.append(
                    {
                        "id": img.id,
                        "kind": img.kind,
                        "width": img.width,
                        "height": img.height,
                        "mime": img.mime,
                        "url": f"/static-demo/media/{filename}",
                    }
                )

            bill_out = None
            if c.bill is not None:
                bill = db.get(Bill, c.bill.id)
                bill_filename = f"{c.slug}-bill.jpg"
                try:
                    (MEDIA_OUT / bill_filename).write_bytes(
                        storage.read_bytes(bill.storage_key_redacted)
                    )
                except Exception as exc:
                    print(f"warning: could not copy redacted bill: {exc}", file=sys.stderr)
                bill_out = {
                    "id": bill.id,
                    "ocr_text": bill.ocr_text,
                    "ocr_items": bill.ocr_items or [],
                    "ocr_total_rm": bill.ocr_total_rm,
                    "ocr_confidence": bill.ocr_confidence,
                    "corrected_items": bill.corrected_items,
                    "corrected_total_rm": bill.corrected_total_rm,
                    "confirmed": bill.confirmed,
                    "redacted_fields": bill.redacted_fields or [],
                    "redacted_image_url": f"/static-demo/media/{bill_filename}",
                }

            findings = [
                {
                    "id": f.id,
                    "check_type": f.check_type,
                    "severity": f.severity,
                    "message": f.message,
                    "details": f.details or {},
                    "created_at": iso(f.created_at),
                }
                for f in c.findings
            ]
            actions = (
                db.query(ReviewAction)
                .filter(ReviewAction.campaign_id == c.id)
                .order_by(ReviewAction.id)
                .all()
            )
            reviewer_names = {u.id: u.name for u in users}
            review_actions = [
                {
                    "id": a.id,
                    "campaign_id": a.campaign_id,
                    "reviewer_id": a.reviewer_id,
                    "reviewer_name": reviewer_names.get(a.reviewer_id),
                    "action": a.action,
                    "reason": a.reason,
                    "created_at": iso(a.created_at),
                }
                for a in actions
            ]
            logs = (
                db.query(AuditLog)
                .filter(AuditLog.entity_type == "campaign", AuditLog.entity_id == c.id)
                .order_by(AuditLog.id)
                .all()
            )
            audit_logs = [
                {
                    "id": log.id,
                    "actor_id": log.actor_id,
                    "action": log.action,
                    "details": log.details or {},
                    "created_at": iso(log.created_at),
                }
                for log in logs
            ]
            updates = []
            for u in sorted(c.updates, key=lambda x: x.id):
                author = db.get(User, u.author_id)
                updates.append(
                    {
                        "id": u.id,
                        "body": u.body,
                        "author_name": author.name if author else "Rescuer",
                        "author_id": u.author_id,
                        "created_at": iso(u.created_at),
                    }
                )
            payments = [
                {
                    "id": p.id,
                    "donor_name": p.donor_name,
                    "amount_rm": p.amount_rm,
                    "reference": p.reference,
                    "status": p.status,
                    "created_at": iso(p.created_at),
                }
                for p in sorted(c.payments, key=lambda x: x.id)
            ]

            campaigns_out.append(
                {
                    "id": c.id,
                    "rescuer_id": c.rescuer_id,
                    "rescuer_name": c.rescuer.name if c.rescuer else None,
                    "slug": c.slug,
                    "pet_name": c.pet_name,
                    "species": c.species,
                    "breed": c.breed,
                    "pet_age": c.pet_age,
                    "story": c.story,
                    "vet_clinic": c.vet_clinic,
                    "goal_rm": c.goal_rm,
                    "bill_total_rm": c.bill_total_rm,
                    "status": c.status,
                    "risk_level": c.risk_level,
                    "created_at": iso(c.created_at),
                    "updated_at": iso(c.updated_at),
                    "submitted_at": iso(c.submitted_at),
                    "decided_at": iso(c.decided_at),
                    "public_at": iso(c.public_at),
                    "images": images_out,
                    "bill": bill_out,
                    "findings": findings,
                    "raised_rm": round(sum(p["amount_rm"] for p in payments), 2),
                    "review_actions": review_actions,
                    "audit_logs": audit_logs,
                    "updates": updates,
                    "payments": payments,
                }
            )

        payload = {
            "users": [
                {
                    "id": u.id,
                    "email": u.email,
                    "name": u.name,
                    "role": u.role,
                    "created_at": iso(u.created_at),
                }
                for u in users
            ],
            "campaigns": campaigns_out,
            "nextIds": next_ids,
        }
        FRONTEND_DATA.parent.mkdir(parents=True, exist_ok=True)
        FRONTEND_DATA.write_text(json.dumps(payload, indent=2))
        print(f"Wrote {FRONTEND_DATA} ({len(campaigns_out)} campaigns)")
        print(f"Copied media to {MEDIA_OUT}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
