"""PawProof ML module: perceptual hashing, tamper signals, baselines and evaluation."""

from .features import extract_features, tamper_heuristic
from .hashing import (
    dhash,
    hamming_distance,
    sha256_bytes,
    signature_correlation,
    visual_signature,
)
from .tamper_model import load_model, predict_tamper_probability, train_model

__all__ = [
    "dhash",
    "extract_features",
    "hamming_distance",
    "load_model",
    "predict_tamper_probability",
    "sha256_bytes",
    "signature_correlation",
    "tamper_heuristic",
    "train_model",
    "visual_signature",
]
