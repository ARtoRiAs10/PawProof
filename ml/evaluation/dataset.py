"""Deterministic train/test sets of synthetic clean, altered and reused bills."""

from __future__ import annotations

from dataclasses import dataclass

from pawproof_ml.synthetic import (
    alter_bill,
    bytes_to_image,
    image_to_bytes,
    render_bill,
    reuse_variant,
)


@dataclass
class LabeledImage:
    image_id: str
    data: bytes
    label: int  # 1 = altered (tamper task) or reused (reuse task)
    group: str


def build_tamper_set(n: int, seed_offset: int, start_seed: int = 0) -> list[LabeledImage]:
    rows: list[LabeledImage] = []
    for i in range(n):
        seed = start_seed + seed_offset + i
        clean = render_bill(seed)
        # Both classes go through the exact same compression history:
        # render -> save at quality 95 -> (optionally edit) -> final save at a
        # randomly chosen quality. A classifier therefore cannot rely on the
        # final JPEG quality or a single-vs-double save shortcut.
        first_bytes = image_to_bytes(clean, quality=95)
        final_quality = [72, 80, 86, 92][seed % 4]
        clean_bytes = image_to_bytes(bytes_to_image(first_bytes), quality=final_quality)
        rows.append(LabeledImage(f"clean-{seed}", clean_bytes, 0, "clean"))
        altered_img = alter_bill(bytes_to_image(first_bytes), seed)
        altered_bytes = image_to_bytes(altered_img, quality=final_quality)
        rows.append(LabeledImage(f"altered-{seed}", altered_bytes, 1, "altered"))
    return rows


def build_reuse_pairs(n: int, seed_offset: int, start_seed: int = 10_000) -> list[tuple[LabeledImage, bytes, int]]:
    """Return (query, reference_bytes, label) pairs.

    Positives: resized/recompressed/rotated copy of the reference bill.
    Negatives: a different clean bill paired with the reference.
    """
    pairs: list[tuple[LabeledImage, bytes, int]] = []
    for i in range(n):
        seed = start_seed + seed_offset + i
        ref_img = render_bill(seed)
        ref_bytes = image_to_bytes(ref_img, quality=95)
        variant_img = reuse_variant(ref_img, seed)
        query_bytes = image_to_bytes(variant_img, quality=70)
        pairs.append((LabeledImage(f"reused-{seed}", query_bytes, 1, "reused"), ref_bytes, 1))

        other_img = render_bill(seed + 500_000)
        other_bytes = image_to_bytes(other_img, quality=95)
        pairs.append((LabeledImage(f"distinct-{seed}", other_bytes, 0, "distinct"), ref_bytes, 0))
    return pairs
