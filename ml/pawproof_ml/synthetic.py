"""Deterministic synthetic veterinary-bill generator.

All documents are fabricated for demos, tests and ML evaluation. No real
people, clinics, or scraped data are used.
"""

from __future__ import annotations

import io
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

SERVICES = [
    ("Consultation", 45.0),
    ("Blood test (CBC)", 85.0),
    ("X-ray", 120.0),
    ("IV drip", 60.0),
    ("Antibiotics", 38.0),
    ("Wound dressing", 55.0),
    ("Deworming", 25.0),
    ("Vaccination", 70.0),
    ("Hospitalisation (1 day)", 90.0),
]

OWNERS = ["Nur Aisyah", "Tan Wei Ming", "Priya Nair", "Ahmad Faiz", "Lim Mei Ling"]
CLINICS = ["Harmony Vet Clinic", "Taman Paws Animal Hospital", "Riverbank Veterinary"]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def pick_items(rng: random.Random, count: int | None = None) -> list[tuple[str, float]]:
    count = count or rng.randint(2, 5)
    chosen = rng.sample(SERVICES, k=min(count, len(SERVICES)))
    return [(name, round(price * rng.choice([0.9, 1.0, 1.0, 1.1]), 2)) for name, price in chosen]


def render_bill(
    seed: int,
    items: list[tuple[str, float]] | None = None,
    total: float | None = None,
    owner: str | None = None,
    phone: str | None = None,
    clinic: str | None = None,
    pet_name: str | None = None,
) -> Image.Image:
    rng = random.Random(seed)
    items = items if items is not None else pick_items(rng)
    true_total = round(sum(p for _, p in items), 2)
    displayed_total = true_total if total is None else total
    owner = owner or OWNERS[seed % len(OWNERS)]
    phone = phone or f"01{rng.randint(2, 9)}-{rng.randint(1000000, 9999999)}"
    clinic = clinic or CLINICS[seed % len(CLINICS)]
    pet_name = pet_name or ["Mochi", "Biscuit", "Luna", "Tiger", "Coco"][seed % 5]

    img = Image.new("RGB", (440, 600), (252, 250, 246))
    d = ImageDraw.Draw(img)
    regular = _font(14)
    small = _font(12)
    bold = _font(18)
    title = _font(22)

    # Vary letterhead/accents per document so different clinics look visually
    # different (as real bills do), while edits to one document keep the rest.
    accents = [
        (196, 92, 77), (58, 122, 110), (72, 102, 160),
        (150, 110, 70), (112, 84, 148), (64, 132, 76),
    ]
    accent = accents[rng.randrange(len(accents))]
    d.rectangle((0, 0, 440, rng.choice([10, 16, 22])), fill=accent)
    logo_x = rng.choice([360, 375, 392])
    logo_r = rng.choice([18, 24, 30])
    d.ellipse((logo_x - logo_r, 26, logo_x + logo_r, 26 + 2 * logo_r), fill=accent)
    d.ellipse(
        (logo_x - logo_r // 2, 26 + logo_r // 2, logo_x + logo_r // 2, 26 + logo_r + logo_r // 2),
        fill=(252, 250, 246),
    )
    footer_h = rng.choice([18, 30, 44])
    d.rectangle((0, 600 - footer_h, 440, 600), fill=accent)
    mx = rng.choice([24, 28, 32])

    ink = (35, 35, 35)
    muted = (95, 95, 95)
    d.text((mx, 20), clinic, fill=ink, font=title)
    d.text((mx, 50), "Demo document - entirely synthetic", fill=muted, font=small)
    d.text((mx, 66), "12 Jalan Contoh, 50000 Kuala Lumpur", fill=muted, font=small)
    d.text((mx, 82), "Tel: 03-1234 5678  |  demo@example.test", fill=muted, font=small)
    d.line((mx, 104, 416, 104), fill=(200, 195, 185), width=1)

    d.text((mx, 116), f"Owner: {owner}", fill=ink, font=regular)
    d.text((mx, 136), f"Phone: {phone}", fill=ink, font=regular)
    d.text((mx, 156), f"Patient: {pet_name} (Demo pet)", fill=ink, font=regular)
    d.text((mx, 176), f"Date: 2026-01-{(seed % 28) + 1:02d}", fill=ink, font=regular)
    d.line((mx, 200, 416, 200), fill=(200, 195, 185), width=1)

    d.text((24, 210), "Description", fill=muted, font=small)
    d.text((330, 210), "Amount (RM)", fill=muted, font=small)
    y = 230
    for name, price in items:
        d.text((24, y), name, fill=ink, font=regular)
        d.text((350, y), f"{price:.2f}", fill=ink, font=regular)
        y += 22
    # Fixed positions so alter_bill() can reliably target the total for all bills.
    d.line((24, 370, 416, 370), fill=(200, 195, 185), width=1)
    d.text((24, 386), "TOTAL", fill=ink, font=bold)
    d.text((330, 386), f"RM {displayed_total:.2f}", fill=ink, font=bold)
    d.text((24, 450), "Thank you for caring for animals.", fill=muted, font=small)
    return img


def image_to_bytes(img: Image.Image, quality: int = 95, fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    if fmt.upper() == "JPEG":
        img.convert("RGB").save(buf, format="JPEG", quality=quality)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def bytes_to_image(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def alter_bill(clean: Image.Image, seed: int) -> Image.Image:
    """Create an edited document: cover the total and redraw a different one."""
    rng = random.Random(seed + 1000)
    img = clean.copy()
    d = ImageDraw.Draw(img)
    # Cover the existing total value area and write a new, larger total.
    d.rectangle((300, 380, 430, 412), fill=(252, 250, 246))
    fake = round(rng.uniform(480, 950), 2)
    d.text((330, 386), f"RM {fake:.2f}", fill=(35, 35, 35), font=_font(18))
    return img


def reuse_variant(clean: Image.Image, seed: int) -> Image.Image:
    """Resized/recompressed/rotated copy of the same image (a 'reused' photo)."""
    rng = random.Random(seed + 2000)
    img = clean.copy()
    w, h = img.size
    scale = rng.uniform(0.72, 0.9)
    img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BICUBIC)
    img = img.rotate(rng.uniform(-1.2, 1.2), resample=Image.Resampling.BICUBIC, expand=False, fillcolor=(252, 250, 246))
    return img
