"""Redact personal data from vet bills before storage/display.

Strategy: OCR word/line boxes are matched against personal-data patterns and
labels (names, phone, email, IC, address). Matched lines are irreversibly
pixelated and blurred in the redacted derivative. If OCR finds no text, the
top region where owner details usually live is redacted as a safe fallback.
"""

from __future__ import annotations

import io
import re

from PIL import Image, ImageFilter

from app.services.ocr import ocr_with_boxes

PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone": re.compile(r"(?:\+?60|0)\d[\d\s-]{7,}"),
    "ic_number": re.compile(r"\b\d{6}-\d{2}-\d{4}\b"),
    "postcode": re.compile(r"\b\d{5}\b"),
    "address": re.compile(r"\b(jalan|lorong|taman|road|street|avenue|blok|block)\b", re.IGNORECASE),
    "owner_label": re.compile(r"\b(owner|pemilik|address|alamat|phone|tel|telefon|email|nric|ic\s*no)\b", re.IGNORECASE),
}


def _redact_region(img: Image.Image, left: int, top: int, right: int, bottom: int, pad: int = 6) -> None:
    w, h = img.size
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(w, right + pad)
    bottom = min(h, bottom + pad)
    if right - left < 2 or bottom - top < 2:
        return
    region = img.crop((left, top, right, bottom))
    # Pixelate, then blur, so text cannot be recovered.
    small = region.resize((max(1, region.width // 14), max(1, region.height // 14)), Image.Resampling.BOX)
    pixelated = small.resize(region.size, Image.Resampling.NEAREST)
    blurred = pixelated.filter(ImageFilter.GaussianBlur(radius=8))
    img.paste(blurred, (left, top))


def redact_bill(image_bytes: bytes) -> tuple[bytes, list[str]]:
    ocr = ocr_with_boxes(image_bytes)
    with Image.open(io.BytesIO(image_bytes)) as src:
        img = src.convert("RGB")
    redacted: set[str] = set()
    lines = ocr.get("lines") or []
    for line in lines:
        text = line.get("text", "")
        categories = [name for name, pat in PATTERNS.items() if pat.search(text)]
        if not categories:
            continue
        redacted.update(categories)
        # Redact the full-width band of the matching row. This also covers words
        # on the same row that OCR split into a separate box (e.g. a name next
        # to an "Owner:" label), while leaving other rows untouched.
        h = max(10, line["height"])
        _redact_region(
            img,
            0,
            int(line["top"] - h * 0.25),
            img.width,
            int(line["top"] + line["height"] + h * 0.25),
            pad=2,
        )

    if not redacted:
        # Safe fallback: hide the header region that normally contains owner details.
        _redact_region(img, 0, 0, img.width, int(img.height * 0.30), pad=0)
        redacted.add("header_region_fallback")

    out = io.BytesIO()
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(out, format="JPEG", quality=92, optimize=True)
    return out.getvalue(), sorted(redacted)


def fully_redact(image_bytes: bytes) -> tuple[bytes, list[str]]:
    """Fallback when targeted redaction fails: blur the entire bill."""
    with Image.open(io.BytesIO(image_bytes)) as src:
        img = src.convert("RGB")
    _redact_region(img, 0, 0, img.width, img.height, pad=0)
    out = io.BytesIO()
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    clean.save(out, format="JPEG", quality=92, optimize=True)
    return out.getvalue(), ["full_image_fallback"]
