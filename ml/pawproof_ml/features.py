"""Image tamper / editing-signal features.

These features only produce signals for a human reviewer. They never make an
automatic decision, and they are not proof that an image was edited.
"""

from __future__ import annotations

import io
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

FEATURE_NAMES = [
    "ela_mean",
    "ela_std",
    "ela_p95",
    "blockiness",
    "noise_residual_std",
    "high_freq_energy",
    "quant_mean",
    "has_exif",
    "has_software_tag",
    "width",
    "height",
]


def _ela(arr_gray: np.ndarray) -> np.ndarray:
    """Error level analysis: diff between original and recompressed image."""
    img = Image.fromarray(arr_gray.astype(np.uint8), mode="L")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    recompressed = np.asarray(Image.open(buf).convert("L"), dtype=np.float32)
    return np.abs(arr_gray.astype(np.float32) - recompressed)


def _blockiness(arr_gray: np.ndarray) -> float:
    """Ratio of discontinuity at 8px JPEG block boundaries vs interior."""
    a = arr_gray.astype(np.float32)
    if a.shape[0] < 16 or a.shape[1] < 16:
        return 0.0
    dx = np.abs(np.diff(a, axis=1))
    dy = np.abs(np.diff(a, axis=0))
    bx = dx[:, 7::8].mean() if dx[:, 7::8].size else 0.0
    ix = np.delete(dx, np.s_[7::8], axis=1).mean() if dx.shape[1] > 1 else 0.0
    by = dy[7::8, :].mean() if dy[7::8, :].size else 0.0
    iy = np.delete(dy, np.s_[7::8], axis=0).mean() if dy.shape[0] > 1 else 0.0
    interior = (ix + iy) / 2.0
    if interior <= 1e-6:
        return 0.0
    return float(((bx + by) / 2.0) / interior)


def _quant_mean(image: Image.Image) -> float:
    try:
        tables = getattr(image, "quantization", None)
        if not tables:
            return 0.0
        lum = tables.get(0) or next(iter(tables.values()))
        return float(np.mean(lum))
    except Exception:
        return 0.0


def extract_features(image: Image.Image, exif_bytes: bytes | None = None, width: int | None = None, height: int | None = None) -> dict[str, float]:
    """Compute numeric editing-signal features for an image."""
    orig_w, orig_h = image.size
    # Work on a bounded grayscale copy for speed.
    work = image.convert("RGB")
    work.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    arr = np.asarray(work.convert("L"), dtype=np.float32)

    ela = _ela(arr)
    dx = np.diff(arr, axis=1) if arr.shape[1] > 1 else np.zeros((1, 1), np.float32)
    dy = np.diff(arr, axis=0) if arr.shape[0] > 1 else np.zeros((1, 1), np.float32)
    high_freq = float((np.abs(dx).mean() + np.abs(dy).mean()) / 2.0)

    software = False
    has_exif = False
    if exif_bytes:
        try:
            exif = image.getexif()
            if len(exif) > 0:
                has_exif = True
            # Tag 0x0131 = Software, 0x0132 = DateTime
            raw = exif_bytes.decode("latin-1", errors="ignore")
            software = "Software" in raw or "Photoshop" in raw or "GIMP" in raw or "Pixlr" in raw
        except Exception:
            has_exif = bool(exif_bytes)

    feats = {
        "ela_mean": float(ela.mean()),
        "ela_std": float(ela.std()),
        "ela_p95": float(np.percentile(ela, 95)),
        "blockiness": _blockiness(arr),
        "noise_residual_std": float(
            np.std(
                arr
                - np.asarray(
                    Image.fromarray(arr.astype(np.uint8)).filter(ImageFilter.MedianFilter(3)),
                    dtype=np.float32,
                )
            )
        ),
        "high_freq_energy": high_freq,
        "quant_mean": _quant_mean(image),
        "has_exif": 1.0 if has_exif else 0.0,
        "has_software_tag": 1.0 if software else 0.0,
        "width": float(width or orig_w),
        "height": float(height or orig_h),
    }
    return feats


def features_to_vector(feats: dict[str, Any]) -> list[float]:
    return [float(feats.get(name, 0.0)) for name in FEATURE_NAMES]


def tamper_heuristic(feats: dict[str, Any]) -> tuple[bool, list[str]]:
    """Simple rule baseline for editing signals.

    Flags if EXIF software traces exist, or if ELA/blockiness exceed fixed
    thresholds. Intentionally simple so the ML model can be compared against it.
    """
    reasons: list[str] = []
    if feats.get("has_software_tag", 0) >= 1:
        reasons.append("EXIF contains an editing-software tag")
    if feats.get("blockiness", 0) > 1.18 and feats.get("ela_mean", 0) > 5.0:
        reasons.append("Recompression/ELA pattern suggests a second save")
    if feats.get("ela_p95", 0) > 45.0:
        reasons.append("Localised error-level spikes suggest a pasted region")
    return (len(reasons) > 0, reasons)
