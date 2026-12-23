"""OCR wrapper with a pluggable backend.

The default backend is Tesseract. A heavier model can be swapped in by
replacing `run_ocr` while keeping the same return shape.
"""

from __future__ import annotations

import io
import logging
import re

from PIL import Image

logger = logging.getLogger(__name__)

try:
    import pytesseract
except Exception:  # pragma: no cover
    pytesseract = None

ITEM_RE = re.compile(r"^(?P<desc>.+?)\s+(?:RM\s*)?(?P<amount>\d{1,7}\.\d{2})\s*$")
TOTAL_RE = re.compile(r"total[^\d]{0,20}(?:rm\s*)?(?P<amount>\d{1,7}\.\d{2})", re.IGNORECASE)

SKIP_DESC = (
    "total",
    "subtotal",
    "owner",
    "phone",
    "tel",
    "address",
    "date",
    "patient",
    "description",
    "amount",
    "thank",
    "demo",
    "invoice",
    "receipt",
)


def parse_bill_text(text: str) -> dict:
    items: list[dict] = []
    seen: set[tuple[str, float]] = set()
    total: float | None = None
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        total_match = TOTAL_RE.search(line)
        if total_match:
            total = float(total_match.group("amount"))
            continue
        m = ITEM_RE.match(line)
        if not m:
            continue
        desc = m.group("desc").strip(" .:-")
        low = desc.lower()
        if not desc or any(k in low for k in SKIP_DESC):
            continue
        amount = round(float(m.group("amount")), 2)
        key = (desc.lower(), amount)
        if key in seen:
            continue
        seen.add(key)
        items.append({"description": desc[:200], "amount": amount})
    # Fallback: if no TOTAL line matched, look for the largest amount near "total".
    if total is None:
        matches = list(TOTAL_RE.finditer(text))
        if matches:
            total = float(matches[-1].group("amount"))
    return {"items": items, "total": total}


def ocr_with_boxes(image_bytes: bytes) -> dict:
    """Run OCR and return text, parsed items/total, confidence and word boxes."""
    empty = {"text": "", "items": [], "total": None, "confidence": None, "lines": []}
    if pytesseract is None:
        return empty
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img = img.convert("RGB")
            text = pytesseract.image_to_string(img)
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    except Exception as exc:  # tesseract missing or image unreadable
        logger.warning("OCR unavailable: %s", exc)
        return empty

    confs = []
    for c in data.get("conf", []):
        try:
            val = float(c)
            if val >= 0:
                confs.append(val)
        except (TypeError, ValueError):
            continue
    confidence = round(sum(confs) / len(confs), 1) if confs else None

    # Build visual lines by vertical proximity rather than Tesseract's block/line ids.
    # Bills are two-column documents, so Tesseract often separates description and
    # amount into different blocks; grouping by row aligns them again.
    words = []
    n = len(data.get("text", []))
    for i in range(n):
        word = (data["text"][i] or "").strip()
        if not word:
            continue
        left, top = int(data["left"][i]), int(data["top"][i])
        width, height = int(data["width"][i]), int(data["height"][i])
        words.append(
            {
                "word": word,
                "left": left,
                "top": top,
                "right": left + width,
                "bottom": top + height,
                "height": max(1, height),
            }
        )
    words.sort(key=lambda w: (w["top"], w["left"]))
    heights = sorted(w["height"] for w in words)
    median_h = heights[len(heights) // 2] if heights else 12
    tolerance = max(10, int(median_h * 0.9))

    rows: list[dict] = []
    for w in words:
        center = (w["top"] + w["bottom"]) / 2
        target = None
        for row in rows:
            if abs(center - row["center"]) <= tolerance and w["left"] >= row["left"] - 5:
                target = row
                break
        if target is None:
            rows.append(
                {
                    "center": center,
                    "left": w["left"],
                    "top": w["top"],
                    "right": w["right"],
                    "bottom": w["bottom"],
                    "words": [w],
                }
            )
        else:
            target["words"].append(w)
            target["left"] = min(target["left"], w["left"])
            target["top"] = min(target["top"], w["top"])
            target["right"] = max(target["right"], w["right"])
            target["bottom"] = max(target["bottom"], w["bottom"])
            target["center"] = (target["top"] + target["bottom"]) / 2

    rows.sort(key=lambda r: r["top"])
    lines = []
    for row in rows:
        row_words = sorted(row["words"], key=lambda w: w["left"])
        lines.append(
            {
                "text": " ".join(w["word"] for w in row_words),
                "left": row["left"],
                "top": row["top"],
                "width": row["right"] - row["left"],
                "height": row["bottom"] - row["top"],
            }
        )

    visual_text = "\n".join(line["text"] for line in lines)
    parsed = parse_bill_text(visual_text)
    return {
        "text": visual_text or text,
        "items": parsed["items"],
        "total": parsed["total"],
        "confidence": confidence,
        "lines": lines,
    }


def run_ocr(image_bytes: bytes) -> dict:
    return ocr_with_boxes(image_bytes)
