"""Upload validation and sanitisation.

Every upload is validated, fully decoded, re-encoded to JPEG, and saved with
no EXIF/metadata. This removes embedded payloads and personal metadata.
"""

from __future__ import annotations

import io

from pawproof_ml.hashing import dhash, sha256_bytes, visual_signature
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class ImageValidationError(ValueError):
    pass


def process_upload(data: bytes) -> dict:
    """Validate and re-encode an uploaded image. Returns sanitized bytes + metadata."""
    settings = get_settings()
    if not data:
        raise ImageValidationError("Empty file")
    if len(data) > settings.max_upload_bytes:
        raise ImageValidationError(
            f"File is too large (max {settings.max_upload_bytes // (1024 * 1024)} MB)"
        )

    original_sha = sha256_bytes(data)
    upload_signals: dict = {"had_exif": False, "exif_software": None, "original_format": None}
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = (probe.format or "").upper()
            upload_signals["original_format"] = fmt
            if fmt not in ALLOWED_FORMATS:
                raise ImageValidationError("Only JPEG, PNG or WebP images are accepted")
            if getattr(probe, "is_animated", False):
                raise ImageValidationError("Animated images are not accepted")
            try:
                exif = probe.getexif()
                if len(exif) > 0:
                    upload_signals["had_exif"] = True
                    software = exif.get(0x0131)
                    if software:
                        upload_signals["exif_software"] = str(software).strip()[:120]
            except Exception:
                pass
            probe.verify()
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                background = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                background.paste(rgba, mask=rgba.split()[-1])
                img = background
            else:
                img = img.convert("RGB")
            max_dim = settings.reencode_max_dimension
            if max(img.size) > max_dim:
                img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            clean = Image.new("RGB", img.size)
            clean.paste(img)
            out = io.BytesIO()
            # Saving a fresh Image object writes no EXIF, ICC, comments or XMP.
            clean.save(out, format="JPEG", quality=92, optimize=True, progressive=True)
            clean_bytes = out.getvalue()
            width, height = clean.size
            phash = dhash(clean)
            signature = visual_signature(clean)
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError("File is not a valid image") from exc

    return {
        "data": clean_bytes,
        "width": width,
        "height": height,
        "mime": "image/jpeg",
        "original_sha256": original_sha,
        "sha256": sha256_bytes(clean_bytes),
        "phash": phash,
        "signature": signature,
        "upload_signals": upload_signals,
    }


def has_metadata(data: bytes) -> bool:
    """Test helper: does a JPEG carry EXIF/comment/ICC/XMP metadata?"""
    with Image.open(io.BytesIO(data)) as img:
        exif = img.getexif()
        if len(exif) > 0:
            return True
        interesting = {"exif", "icc_profile", "comment", "xmp", "photoshop", "adobe"}
        return bool(interesting.intersection(img.info.keys()) and any(
            img.info.get(k) for k in interesting.intersection(img.info.keys())
        ))
