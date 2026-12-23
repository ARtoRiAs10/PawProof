"""Exact and perceptual hashing helpers used by the reuse detector."""

from __future__ import annotations

import base64
import hashlib
import io

import numpy as np
from PIL import Image


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Difference hash as a 64-bit hex string. Robust to resizing/recompression."""
    img = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(img.getdata())
    bits = 0
    value = 0
    for row in range(hash_size):
        base = row * (hash_size + 1)
        for col in range(hash_size):
            left = pixels[base + col]
            right = pixels[base + col + 1]
            value = (value << 1) | (1 if left > right else 0)
            bits += 1
    return f"{value:0{bits // 4}x}"


def hamming_distance(hash_a: str, hash_b: str) -> int:
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return 64
    return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")


def dhash_bytes(data: bytes) -> str:
    with Image.open(io.BytesIO(data)) as img:
        return dhash(img)


def visual_signature(image: Image.Image, size: int = 16) -> str:
    """Compact 16x16 grayscale thumbnail (base64) used for similarity scoring.

    dHash alone is too coarse for documents that share a layout template;
    normalised correlation of this thumbnail separates reused images from
    different documents much better while staying robust to resizing and
    recompression.
    """
    thumb = image.convert("L").resize((size, size), Image.Resampling.LANCZOS)
    return base64.b64encode(thumb.tobytes()).decode("ascii")


def signature_correlation(sig_a: str, sig_b: str) -> float:
    """Pearson correlation between two visual signatures in [-1, 1]."""
    if not sig_a or not sig_b:
        return -1.0
    try:
        a = np.frombuffer(base64.b64decode(sig_a), dtype=np.uint8).astype(np.float32)
        b = np.frombuffer(base64.b64decode(sig_b), dtype=np.uint8).astype(np.float32)
    except Exception:
        return -1.0
    if a.size == 0 or a.size != b.size:
        return -1.0
    a = a - a.mean()
    b = b - b.mean()
    denom = float(a.std() * b.std())
    if denom <= 1e-6:
        return 0.0
    return float((a * b).mean() / denom)


def signature_from_bytes(data: bytes, size: int = 16) -> str:
    with Image.open(io.BytesIO(data)) as img:
        return visual_signature(img, size=size)
