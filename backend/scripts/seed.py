"""Seed PawProof with entirely fictional demo data.

Usage (from backend/):
    .venv/bin/python scripts/seed.py

This DROPS and recreates all tables. Never run against production data.
All names, pets, clinics, bills and payments are made up.
"""

from __future__ import annotations

import io
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import UTC

from pawproof_ml.synthetic import (
    alter_bill,
    bytes_to_image,
    image_to_bytes,
    render_bill,
)
from PIL import Image, ImageDraw, ImageFont

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models import (
    Base,
    Bill,
    Campaign,
    CampaignImage,
    CampaignStatus,
    DonorUpdate,
    ImageKind,
    SandboxPayment,
    User,
    UserRole,
)
from app.services import ocr, redaction, storage
from app.services.audit import log_audit
from app.services.images import process_upload
from app.services.integrity import run_integrity_checks

DEMO_PASSWORD = "DemoPass123!"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _font(size: int):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def render_pet_photo(seed: int, pet_name: str, species: str) -> bytes:
    """Draw a clearly synthetic warm placeholder 'photo' of a pet.

    Composition deliberately varies with seed/name so different demo pets do
    not collide under perceptual hashing.
    """
    palettes = [
        ((255, 225, 200), (240, 160, 110), (92, 62, 48)),
        ((210, 232, 224), (130, 175, 160), (58, 78, 70)),
        ((232, 222, 242), (165, 140, 195), (72, 56, 92)),
        ((250, 235, 190), (225, 190, 100), (95, 74, 40)),
        ((214, 228, 244), (130, 160, 200), (48, 66, 92)),
    ]
    idx = (seed + sum(ord(c) for c in pet_name)) % len(palettes)
    top, bottom, ink = palettes[idx]
    w, h = 900, 675
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        d.line((0, y, w, y), fill=color)

    # Large background shapes vary per pet so perceptual hashes differ.
    if idx % 3 == 0:
        for i in range(0, w, 120):
            d.rectangle((i, 0, i + 55, h), fill=tuple(min(255, c + 12) for c in top))
    elif idx % 3 == 1:
        for i in range(6):
            d.ellipse((60 + i * 140, 40 + (i % 2) * 380, 220 + i * 140, 260 + (i % 2) * 380), fill=tuple(max(0, c - 18) for c in bottom))
    else:
        d.polygon([(0, h), (w, 80), (w, h)], fill=tuple(max(0, c - 15) for c in bottom))

    cx = 450 + ((seed * 97) % 180) - 90
    cy = 390 + ((seed * 53) % 100) - 50
    d.ellipse((cx - 220, cy - 230, cx + 220, cy + 230), fill=(255, 250, 242))
    if species.lower() in ("cat", "rabbit"):
        ear_h = 130 if species.lower() == "cat" else 190
        d.polygon([(cx - 150, cy - 120), (cx - 110, cy - 120 - ear_h), (cx - 30, cy - 170)], fill=ink)
        d.polygon([(cx + 150, cy - 120), (cx + 110, cy - 120 - ear_h), (cx + 30, cy - 170)], fill=ink)
    else:
        d.ellipse((cx - 190, cy - 230, cx - 50, cy - 60), fill=ink)
        d.ellipse((cx + 50, cy - 230, cx + 190, cy - 60), fill=ink)
    d.ellipse((cx - 150, cy - 130, cx + 150, cy + 170), fill=ink)
    d.ellipse((cx - 110, cy - 50, cx - 30, cy + 30), fill=(255, 250, 242))
    d.ellipse((cx + 30, cy - 50, cx + 110, cy + 30), fill=(255, 250, 242))
    d.ellipse((cx - 75, cy - 15, cx - 45, cy + 15), fill=ink)
    d.ellipse((cx + 45, cy - 15, cx + 75, cy + 15), fill=ink)
    d.ellipse((cx - 22, cy + 45, cx + 22, cy + 89), fill=(220, 130, 120))
    d.arc((cx - 50, cy + 30, cx + 50, cy + 120), start=20, end=160, fill=(255, 250, 242), width=8)
    d.rounded_rectangle((24, 24, 340, 78), radius=14, fill=(255, 250, 242))
    d.text((40, 36), f"{pet_name} • DEMO PET", fill=ink, font=_font(24))
    d.text((24, h - 46), "Synthetic demo photo — not a real animal", fill=(255, 250, 242), font=_font(18))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=90)
    return out.getvalue()


def _store_image(campaign: Campaign, kind: str, raw: bytes, db, filename: str) -> CampaignImage:
    processed = process_upload(raw)
    key = f"campaigns/{campaign.id}/{secrets.token_hex(12)}.jpg"
    storage.save_bytes(key, processed["data"])
    img = CampaignImage(
        campaign_id=campaign.id,
        kind=kind,
        storage_key=key,
        original_filename=filename,
        mime=processed["mime"],
        width=processed["width"],
        height=processed["height"],
        byte_size=len(processed["data"]),
        sha256=processed["sha256"],
        phash=processed["phash"],
        signature=processed["signature"],
        upload_signals=processed["upload_signals"],
    )
    db.add(img)
    db.flush()
    return img


def _store_bill(
    campaign: Campaign,
    raw: bytes,
    db,
    items: list[tuple[str, float]] | None = None,
    corrected_total: float | None = None,
) -> Bill:
    processed = process_upload(raw)
    clean = processed["data"]
    redacted, fields = redaction.redact_bill(clean)
    ocr_result = ocr.run_ocr(clean)
    key_orig = f"campaigns/{campaign.id}/bill-original-{secrets.token_hex(8)}.jpg"
    key_red = f"campaigns/{campaign.id}/bill-redacted-{secrets.token_hex(8)}.jpg"
    storage.save_bytes(key_orig, clean)
    storage.save_bytes(key_red, redacted)

    bill_image = _store_image(campaign, ImageKind.BILL.value, raw, db, "demo-bill.jpg")
    # The seed bill image uses its own storage key; remove the duplicate copy.
    storage.delete(bill_image.storage_key)
    bill_image.storage_key = key_orig

    bill = Bill(
        campaign_id=campaign.id,
        storage_key_original=key_orig,
        storage_key_redacted=key_red,
        ocr_text=ocr_result["text"],
        ocr_items=ocr_result["items"],
        ocr_total_rm=ocr_result["total"],
        ocr_confidence=ocr_result["confidence"],
        corrected_items=[{"description": d, "amount": a} for d, a in items] if items else None,
        corrected_total_rm=(
            corrected_total
            if corrected_total is not None
            else (round(sum(a for _, a in items), 2) if items else None)
        ),
        confirmed=items is not None,
        redacted_fields=fields,
    )
    db.add(bill)
    campaign.bill = bill
    db.flush()
    return bill


def main() -> None:
    print("Seeding PawProof DEMO database (drops and recreates all tables)...")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    settings_media = storage._root()
    for child in settings_media.glob("campaigns/*"):
        if child.is_dir():
            for f in child.iterdir():
                f.unlink()

    db = SessionLocal()
    try:
        rescuer = User(
            email="rescuer@demo.pawproof.my",
            name="Aisyah Rahman",
            password_hash=hash_password(DEMO_PASSWORD),
            role=UserRole.RESCUER.value,
        )
        rescuer2 = User(
            email="rescuer2@demo.pawproof.my",
            name="Farid Hassan",
            password_hash=hash_password(DEMO_PASSWORD),
            role=UserRole.RESCUER.value,
        )
        reviewer = User(
            email="reviewer@demo.pawproof.my",
            name="Daniel Lim",
            password_hash=hash_password(DEMO_PASSWORD),
            role=UserRole.REVIEWER.value,
        )
        admin = User(
            email="admin@demo.pawproof.my",
            name="Sofia Tan",
            password_hash=hash_password(DEMO_PASSWORD),
            role=UserRole.ADMIN.value,
        )
        db.add_all([rescuer, rescuer2, reviewer, admin])
        db.flush()

        # --- Approved campaign 1: Mochi (cat) ---
        mochi_items = [
            ("Consultation", 45.0),
            ("Blood test (CBC)", 85.0),
            ("X-ray", 120.0),
            ("IV drip", 60.0),
            ("Antibiotics", 38.0),
        ]
        mochi_total = sum(a for _, a in mochi_items)  # 348.00
        mochi = Campaign(
            rescuer_id=rescuer.id,
            slug="mochi-the-brave-kitten",
            pet_name="Mochi",
            species="Cat",
            breed="Domestic Shorthair",
            pet_age="2 years",
            story=(
                "Mochi was found limping behind a wet market with a suspected fracture. "
                "A kind feeder brought her to the clinic. She needs an X-ray, IV fluids and "
                "a course of antibiotics before she can go to a foster home. Every ringgit "
                "goes straight to the vet bill, and receipts are posted as updates."
            ),
            vet_clinic="Harmony Vet Clinic (Demo)",
            goal_rm=450.0,
            bill_total_rm=mochi_total,
            status=CampaignStatus.APPROVED.value,
        )
        db.add(mochi)
        db.flush()
        _store_image(mochi, ImageKind.PET.value, render_pet_photo(1, "Mochi", "cat"), db, "mochi-demo.jpg")
        mochi_raw = image_to_bytes(render_bill(11, items=mochi_items, clinic="Harmony Vet Clinic (Demo)", pet_name="Mochi"), quality=88)
        _store_bill(mochi, mochi_raw, db, items=mochi_items)
        db.add_all(
            [
                SandboxPayment(campaign_id=mochi.id, donor_name="Aina", amount_rm=100.0, reference="SBX-DEMO0001"),
                SandboxPayment(campaign_id=mochi.id, donor_name="Anonymous", amount_rm=80.0, reference="SBX-DEMO0002"),
                DonorUpdate(
                    campaign_id=mochi.id,
                    author_id=rescuer.id,
                    body="Mochi's X-ray is done and the vet is optimistic! Surgery is scheduled for Friday. Thank you for the support so far. (Demo update)",
                ),
            ]
        )
        from datetime import datetime

        mochi.submitted_at = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)
        mochi.decided_at = datetime(2026, 1, 5, 15, 30, tzinfo=UTC)
        mochi.public_at = datetime(2026, 1, 5, 15, 30, tzinfo=UTC)

        # --- Approved campaign 2: Coco (rabbit) ---
        coco_items = [
            ("Consultation", 40.0),
            ("Dental trimming", 130.0),
            ("Medication", 55.0),
        ]
        coco_total = sum(a for _, a in coco_items)
        coco = Campaign(
            rescuer_id=rescuer2.id,
            slug="coco-hopeful-bunny",
            pet_name="Coco",
            species="Rabbit",
            breed="Mixed",
            pet_age="1 year",
            story=(
                "Coco stopped eating and was grinding his teeth in pain. The vet found overgrown "
                "molars that needed trimming under sedation. Coco is now home and eating hay again, "
                "but the bill is still open. The full cost breakdown is shown below. (Demo story)"
            ),
            vet_clinic="Taman Paws Animal Hospital (Demo)",
            goal_rm=260.0,
            bill_total_rm=coco_total,
            status=CampaignStatus.APPROVED.value,
            submitted_at=datetime(2026, 1, 8, 10, 0, tzinfo=UTC),
            decided_at=datetime(2026, 1, 8, 17, 0, tzinfo=UTC),
            public_at=datetime(2026, 1, 8, 17, 0, tzinfo=UTC),
        )
        db.add(coco)
        db.flush()
        _store_image(coco, ImageKind.PET.value, render_pet_photo(2, "Coco", "rabbit"), db, "coco-demo.jpg")
        coco_raw = image_to_bytes(render_bill(12, items=coco_items, clinic="Taman Paws Animal Hospital (Demo)", pet_name="Coco"), quality=88)
        _store_bill(coco, coco_raw, db, items=coco_items)
        db.add_all(
            [
                SandboxPayment(campaign_id=coco.id, donor_name="Wei Ming", amount_rm=150.0, reference="SBX-DEMO0003"),
                SandboxPayment(campaign_id=coco.id, donor_name="Priya", amount_rm=110.0, reference="SBX-DEMO0004"),
                DonorUpdate(
                    campaign_id=coco.id,
                    author_id=rescuer2.id,
                    body="Coco finished his medication and is eating normally again. Receipts are attached to the campaign. (Demo update)",
                ),
            ]
        )

        # --- Submitted campaign for reviewer queue: Biscuit (dog) with flags ---
        biscuit_items = [("Consultation", 50.0), ("X-ray", 120.0), ("IV drip", 60.0)]
        biscuit = Campaign(
            rescuer_id=rescuer.id,
            slug="biscuit-roadside-rescue",
            pet_name="Biscuit",
            species="Dog",
            breed="Mixed Breed",
            pet_age="4 years",
            story=(
                "Biscuit was hit by a motorbike near a construction site and could not stand on his "
                "back leg. A passer-by rushed him to the clinic. The bill total looks higher than "
                "the listed items, so we are checking the receipt with the clinic. (Demo story)"
            ),
            vet_clinic="Riverbank Veterinary (Demo)",
            goal_rm=500.0,
            bill_total_rm=620.0,
            status=CampaignStatus.SUBMITTED.value,
            submitted_at=datetime(2026, 1, 10, 8, 15, tzinfo=UTC),
        )
        db.add(biscuit)
        db.flush()
        # Deliberately reuse Mochi's demo photo and an altered bill to exercise flags.
        _store_image(
            biscuit,
            ImageKind.PET.value,
            render_pet_photo(1, "Mochi", "cat"),
            db,
            "reused-mochi-demo.jpg",
        )
        _store_image(
            biscuit,
            ImageKind.PET.value,
            render_pet_photo(3, "Biscuit", "dog"),
            db,
            "biscuit-demo.jpg",
        )
        base_bill = render_bill(13, items=biscuit_items, total=620.0, clinic="Riverbank Veterinary (Demo)", pet_name="Biscuit")
        altered = alter_bill(bytes_to_image(image_to_bytes(base_bill, quality=95)), 13)
        # Simulate an edit saved by an image editor: EXIF still carries a Software tag.
        exif = Image.Exif()
        exif[0x0131] = "PawProof Demo Editor"
        buf = io.BytesIO()
        altered.save(buf, format="JPEG", quality=82, exif=exif)
        biscuit_raw = buf.getvalue()
        _store_bill(biscuit, biscuit_raw, db, items=biscuit_items, corrected_total=620.0)
        # Mark as submitted and run the real integrity checks (cannot be confirmed yet).
        biscuit.bill.confirmed = True
        run_integrity_checks(db, biscuit)
        log_audit(db, rescuer.id, "campaign_submitted", "campaign", biscuit.id)
        db.commit()

        # --- Draft campaign: Luna (cat) ---
        luna = Campaign(
            rescuer_id=rescuer.id,
            slug="luna-needs-a-checkup",
            pet_name="Luna",
            species="Cat",
            breed="Domestic Shorthair",
            pet_age="8 months",
            story="Luna has a persistent cough and needs a check-up. Draft campaign — story will be expanded. (Demo story)",
            vet_clinic="Harmony Vet Clinic (Demo)",
            goal_rm=200.0,
            status=CampaignStatus.DRAFT.value,
        )
        db.add(luna)
        db.flush()
        _store_image(luna, ImageKind.PET.value, render_pet_photo(4, "Luna", "cat"), db, "luna-demo.jpg")
        luna_items = [("Consultation", 45.0), ("Blood test (CBC)", 85.0), ("Medication", 38.0)]
        luna_raw = image_to_bytes(
            render_bill(15, items=luna_items, clinic="Harmony Vet Clinic (Demo)", pet_name="Luna"),
            quality=88,
        )
        # Unconfirmed OCR result so the rescuer can practise correcting it.
        luna_bill = _store_bill(luna, luna_raw, db, items=None)
        luna.bill_total_rm = luna_bill.ocr_total_rm

        log_audit(db, admin.id, "demo_seeded", "system", None, {"demo": True})
        db.commit()
        print("Seeded demo data:")
        print("  rescuer@demo.pawproof.my / DemoPass123!")
        print("  reviewer@demo.pawproof.my / DemoPass123!")
        print("  admin@demo.pawproof.my / DemoPass123!")
        print("  Approved: /campaigns/mochi-the-brave-kitten, /campaigns/coco-hopeful-bunny")
        print("  Reviewer queue: Biscuit (submitted, flagged)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
