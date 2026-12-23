"""Compose Reddit/social showcase images from the live Pages screenshots.

Usage (from repo root):
    backend/.venv/bin/python backend/scripts/make_showcase.py

Requires screenshots/showcase-{home,campaign,bill-review,reviewer-queue}-{mobile,desktop}.png
(captured by frontend/scripts/showcase.spec.ts).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "screenshots"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

BG = (37, 30, 25)
INK = (255, 250, 242)
MUTED = (206, 190, 172)
ACCENT = (213, 122, 74)


def font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def rounded_paste(canvas: Image.Image, img: Image.Image, x: int, y: int, radius: int = 14) -> None:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=radius, fill=255)
    canvas.paste(img, (x, y), mask)


def compose_desktop() -> Path:
    names = ["home", "campaign", "bill-review", "reviewer-queue"]
    tiles = []
    for name in names:
        img = Image.open(SHOTS / f"showcase-{name}-desktop.png").convert("RGB")
        tiles.append(img.resize((720, 450), Image.Resampling.LANCZOS))
    pad, gap, header = 24, 16, 112
    w = pad * 2 + 720 * 2 + gap
    h = header + pad + 450 * 2 + gap + pad
    canvas = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(canvas)
    d.text((pad, 18), "PawProof", fill=ACCENT, font=font(BOLD, 34))
    d.text((pad + 190, 26), "Vet-bill fundraising with receipts people can trust", fill=INK, font=font(BOLD, 22))
    d.text(
        (pad, 66),
        "Live static demo: PetFinder Kaggle starter profiles + synthetic bills · human review · sandbox payments only",
        fill=MUTED,
        font=font(REGULAR, 16),
    )
    for i, tile in enumerate(tiles):
        col, row = i % 2, i // 2
        x = pad + col * (720 + gap)
        y = header + row * (450 + gap)
        rounded_paste(canvas, tile, x, y)
    out = SHOTS / "reddit-showcase-desktop.png"
    canvas.save(out, optimize=True)
    return out


def compose_mobile() -> Path:
    names = ["home", "campaign", "bill-review", "reviewer-queue"]
    tiles = []
    for name in names:
        img = Image.open(SHOTS / f"showcase-{name}-mobile.png").convert("RGB")
        tiles.append(img.resize((300, 649), Image.Resampling.LANCZOS))
    pad, gap, header = 24, 16, 110
    w = pad * 2 + 300 * 4 + gap * 3
    h = header + 649 + pad * 2
    canvas = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(canvas)
    d.text((pad, 18), "PawProof", fill=ACCENT, font=font(BOLD, 34))
    d.text((pad + 190, 26), "Mobile-first demo — 390px screens", fill=INK, font=font(BOLD, 22))
    d.text(
        (pad, 66),
        "Upload bill → OCR correction → reviewer flags → public cost breakdown + sandbox donations",
        fill=MUTED,
        font=font(REGULAR, 16),
    )
    for i, tile in enumerate(tiles):
        x = pad + i * (300 + gap)
        rounded_paste(canvas, tile, x, header)
    out = SHOTS / "reddit-showcase-mobile.png"
    canvas.save(out, optimize=True)
    return out


if __name__ == "__main__":
    print("Wrote", compose_desktop())
    print("Wrote", compose_mobile())
