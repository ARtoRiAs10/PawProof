"""Candidate tamper-signal classifier: logistic regression on image features.

Trained only on synthetic, generated documents. Outputs a probability that a
document shows editing signals; it is a triage aid for humans, not a verdict.
"""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_NAMES, features_to_vector

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "artifacts"
DEFAULT_MODEL_PATH = ARTIFACT_DIR / "tamper_model.pkl"
THRESHOLD = 0.5


def train_model(rows: list[dict], labels: list[int], seed: int = 42) -> Pipeline:
    X = np.array([features_to_vector(r) for r in rows], dtype=np.float64)
    y = np.array(labels, dtype=np.int64)
    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                LogisticRegression(max_iter=2000, random_state=seed, class_weight="balanced"),
            ),
        ]
    )
    pipe.fit(X, y)
    return pipe


def save_model(model: Pipeline, path: Path = DEFAULT_MODEL_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        pickle.dump(model, fh)


def load_model(path: Path = DEFAULT_MODEL_PATH) -> Pipeline | None:
    if not path.exists():
        return None
    try:
        with open(path, "rb") as fh:
            return pickle.load(fh)
    except Exception:
        return None


def predict_tamper_probability(model: Pipeline | None, feats: dict) -> float | None:
    if model is None:
        return None
    X = np.array([features_to_vector(feats)], dtype=np.float64)
    proba = model.predict_proba(X)[0]
    classes = list(model.classes_)
    idx = classes.index(1) if 1 in classes else 0
    return float(proba[idx])


__all__ = [
    "ARTIFACT_DIR",
    "DEFAULT_MODEL_PATH",
    "FEATURE_NAMES",
    "THRESHOLD",
    "load_model",
    "predict_tamper_probability",
    "save_model",
    "train_model",
]
