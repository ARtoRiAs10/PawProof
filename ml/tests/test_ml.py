

from pawproof_ml.features import extract_features, tamper_heuristic
from pawproof_ml.hashing import dhash, hamming_distance, sha256_bytes
from pawproof_ml.synthetic import (
    bytes_to_image,
    image_to_bytes,
    render_bill,
    reuse_variant,
)


def test_dhash_identical_and_different():
    img = render_bill(1)
    h1 = dhash(img)
    h2 = dhash(img.copy())
    assert h1 == h2
    assert hamming_distance(h1, h2) == 0
    other = dhash(render_bill(2))
    assert hamming_distance(h1, other) > 4


def test_dhash_robust_to_reuse_variant():
    img = render_bill(1)
    variant = bytes_to_image(image_to_bytes(reuse_variant(img, 1), quality=70))
    assert hamming_distance(dhash(img), dhash(variant)) <= 6


def test_features_and_heuristic_shapes():
    img = render_bill(4)
    feats = extract_features(img)
    assert set(feats) >= {"ela_mean", "blockiness", "has_software_tag"}
    flagged, reasons = tamper_heuristic(feats)
    assert isinstance(flagged, bool)
    assert isinstance(reasons, list)


def test_sha256_bytes_stable():
    data = b"pawproof"
    assert sha256_bytes(data) == sha256_bytes(b"pawproof")
    assert sha256_bytes(data) != sha256_bytes(b"other")
