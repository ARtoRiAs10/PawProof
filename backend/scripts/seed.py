"""Seed PawProof demo data.

Usage (from backend/):
    .venv/bin/python scripts/seed.py

This DROPS and recreates all tables. Never run against production data.

Pet profiles and stories come from a small, attributed subset of the public
PetFinder.my Kaggle starter dataset (backend/data/petfinder_sample.csv, loaded
through scripts/petfinder.py). Rescuer accounts, clinics, vet bills, pet
placeholder photos, payments and donor updates are synthetic. No live
PetFinder.my data is scraped.
"""

from __future__ import annotations

import io
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import UTC, datetime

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
from petfinder import load_seed_records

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

        records = load_seed_records()
        if len(records) < 4:
            raise RuntimeError("PetFinder starter sample is missing expected demo rows")
        nibble_rec, skippy_rec, baobob_rec, mocha_rec = records[:4]

        # --- Approved campaign 1: Nibble (actual PetFinder starter profile) ---
        nibble_items = [
            ("Consultation", 45.0),
            ("Blood test (CBC)", 85.0),
            ("X-ray", 120.0),
            ("IV drip", 60.0),
            ("Antibiotics", 38.0),
        ]
        nibble_total = sum(a for _, a in nibble_items)  # 348.00
        nibble_campaign = Campaign(
            rescuer_id=rescuer.id,
            slug="nibble-the-playful-kitten",
            pet_name=nibble_rec["pet_name"],
            species=nibble_rec["species"],
            breed=nibble_rec["breed"],
            pet_age=nibble_rec["pet_age"],
            story=nibble_rec["story"],
            vet_clinic="Harmony Vet Clinic (Demo)",
            goal_rm=450.0,
            bill_total_rm=nibble_total,
            status=CampaignStatus.APPROVED.value,
        )
        db.add(nibble_campaign)
        db.flush()
        _store_image(
            nibble_campaign,
            ImageKind.PET.value,
            render_pet_photo(1, nibble_rec["pet_name"], nibble_rec["species"].lower()),
            db,
            "nibble-demo.jpg",
        )
        nibble_raw = image_to_bytes(
            render_bill(
                11,
                items=nibble_items,
                clinic="Harmony Vet Clinic (Demo)",
                pet_name=nibble_rec["pet_name"],
            ),
            quality=88,
        )
        _store_bill(nibble_campaign, nibble_raw, db, items=nibble_items)
        db.add_all(
            [
                SandboxPayment(
                    campaign_id=nibble_campaign.id,
                    donor_name="Aina",
                    amount_rm=100.0,
                    reference="SBX-DEMO0001",
                ),
                SandboxPayment(
                    campaign_id=nibble_campaign.id,
                    donor_name="Anonymous",
                    amount_rm=80.0,
                    reference="SBX-DEMO0002",
                ),
                DonorUpdate(
                    campaign_id=nibble_campaign.id,
                    author_id=rescuer.id,
                    body=(
                        "Nibble's X-ray is done and the vet is optimistic! Treatment is "
                        "scheduled for Friday. Thank you for the support so far. (Demo update)"
                    ),
                ),
            ]
        )
        nibble_campaign.submitted_at = datetime(2026, 1, 5, 9, 0, tzinfo=UTC)
        nibble_campaign.decided_at = datetime(2026, 1, 5, 15, 30, tzinfo=UTC)
        nibble_campaign.public_at = datetime(2026, 1, 5, 15, 30, tzinfo=UTC)

        # --- Approved campaign 2: Skippy (actual PetFinder starter profile) ---
        skippy_items = [
            ("Consultation", 40.0),
            ("Dental trimming", 130.0),
            ("Medication", 55.0),
        ]
        skippy_total = sum(a for _, a in skippy_items)
        skippy_campaign = Campaign(
            rescuer_id=rescuer2.id,
            slug="skippy-the-friendly-dog",
            pet_name=skippy_rec["pet_name"],
            species=skippy_rec["species"],
            breed=skippy_rec["breed"],
            pet_age=skippy_rec["pet_age"],
            story=skippy_rec["story"],
            vet_clinic="Taman Paws Animal Hospital (Demo)",
            goal_rm=260.0,
            bill_total_rm=skippy_total,
            status=CampaignStatus.APPROVED.value,
            submitted_at=datetime(2026, 1, 8, 10, 0, tzinfo=UTC),
            decided_at=datetime(2026, 1, 8, 17, 0, tzinfo=UTC),
            public_at=datetime(2026, 1, 8, 17, 0, tzinfo=UTC),
        )
        db.add(skippy_campaign)
        db.flush()
        _store_image(
            skippy_campaign,
            ImageKind.PET.value,
            render_pet_photo(2, skippy_rec["pet_name"], skippy_rec["species"].lower()),
            db,
            "skippy-demo.jpg",
        )
        skippy_raw = image_to_bytes(
            render_bill(
                12,
                items=skippy_items,
                clinic="Taman Paws Animal Hospital (Demo)",
                pet_name=skippy_rec["pet_name"],
            ),
            quality=88,
        )
        _store_bill(skippy_campaign, skippy_raw, db, items=skippy_items)
        db.add_all(
            [
                SandboxPayment(
                    campaign_id=skippy_campaign.id,
                    donor_name="Wei Ming",
                    amount_rm=150.0,
                    reference="SBX-DEMO0003",
                ),
                SandboxPayment(
                    campaign_id=skippy_campaign.id,
                    donor_name="Priya",
                    amount_rm=110.0,
                    reference="SBX-DEMO0004",
                ),
                DonorUpdate(
                    campaign_id=skippy_campaign.id,
                    author_id=rescuer2.id,
                    body=(
                        "Skippy finished her medication and is eating normally again. "
                        "Receipts are attached to the campaign. (Demo update)"
                    ),
                ),
            ]
        )

        # --- Submitted campaign for reviewer queue: Baobob, with flags ---
        baobob_items = [("Consultation", 50.0), ("X-ray", 120.0), ("IV drip", 60.0)]
        baobob = Campaign(
            rescuer_id=rescuer.id,
            slug="baobob-street-puppy",
            pet_name=baobob_rec["pet_name"],
            species=baobob_rec["species"],
            breed=baobob_rec["breed"],
            pet_age=baobob_rec["pet_age"],
            story=baobob_rec["story"],
            vet_clinic="Riverbank Veterinary (Demo)",
            goal_rm=500.0,
            bill_total_rm=620.0,
            status=CampaignStatus.SUBMITTED.value,
            submitted_at=datetime(2026, 1, 10, 8, 15, tzinfo=UTC),
        )
        db.add(baobob)
        db.flush()
        # Deliberately reuse Nibble's demo placeholder photo and alter the bill to exercise flags.
        _store_image(
            baobob,
            ImageKind.PET.value,
            render_pet_photo(1, nibble_rec["pet_name"], nibble_rec["species"].lower()),
            db,
            "reused-nibble-demo.jpg",
        )
        _store_image(
            baobob,
            ImageKind.PET.value,
            render_pet_photo(3, baobob_rec["pet_name"], baobob_rec["species"].lower()),
            db,
            "baobob-demo.jpg",
        )
        base_bill = render_bill(
            13,
            items=baobob_items,
            total=620.0,
            clinic="Riverbank Veterinary (Demo)",
            pet_name=baobob_rec["pet_name"],
        )
        altered = alter_bill(bytes_to_image(image_to_bytes(base_bill, quality=95)), 13)
        # Simulate an edit saved by an image editor: EXIF still carries a Software tag.
        exif = Image.Exif()
        exif[0x0131] = "PawProof Demo Editor"
        buf = io.BytesIO()
        altered.save(buf, format="JPEG", quality=82, exif=exif)
        baobob_raw = buf.getvalue()
        _store_bill(baobob, baobob_raw, db, items=baobob_items, corrected_total=620.0)
        baobob.bill.confirmed = True
        run_integrity_checks(db, baobob)
        log_audit(db, rescuer.id, "campaign_submitted", "campaign", baobob.id)
        db.commit()

        # --- Draft campaign: Mocha (actual PetFinder starter profile) ---
        mocha_campaign = Campaign(
            rescuer_id=rescuer.id,
            slug="mocha-the-siamese",
            pet_name=mocha_rec["pet_name"],
            species=mocha_rec["species"],
            breed=mocha_rec["breed"],
            pet_age=mocha_rec["pet_age"],
            story=mocha_rec["story"],
            vet_clinic="Harmony Vet Clinic (Demo)",
            goal_rm=300.0,
            status=CampaignStatus.DRAFT.value,
        )
        db.add(mocha_campaign)
        db.flush()
        _store_image(
            mocha_campaign,
            ImageKind.PET.value,
            render_pet_photo(4, mocha_rec["pet_name"], mocha_rec["species"].lower()),
            db,
            "mocha-demo.jpg",
        )
        mocha_items = [("Consultation", 45.0), ("Blood test (CBC)", 85.0), ("Medication", 38.0)]
        mocha_raw = image_to_bytes(
            render_bill(
                15,
                items=mocha_items,
                clinic="Harmony Vet Clinic (Demo)",
                pet_name=mocha_rec["pet_name"],
            ),
            quality=88,
        )
        # Unconfirmed OCR result so the rescuer can practise correcting it.
        mocha_bill = _store_bill(mocha_campaign, mocha_raw, db, items=None)
        mocha_campaign.bill_total_rm = mocha_bill.ocr_total_rm

        log_audit(
            db,
            admin.id,
            "demo_seeded",
            "system",
            None,
            {
                "demo": True,
                "pet_profiles": "PetFinder.my Kaggle starter sample (petfinder-mini.csv rows 0,41,136,97)",
                "bills_and_payments": "synthetic",
            },
        )
        db.commit()
        print("Seeded demo data (actual PetFinder starter profiles + synthetic bills):")
        print("  rescuer@demo.pawproof.my / DemoPass123!")
        print("  reviewer@demo.pawproof.my / DemoPass123!")
        print("  admin@demo.pawproof.my / DemoPass123!")
        print("  Approved: /campaigns/nibble-the-playful-kitten, /campaigns/skippy-the-friendly-dog")
        print("  Reviewer queue: Baobob (submitted, flagged)")
        print("  Draft: /campaigns/manage/4/bill-review (Mocha)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
