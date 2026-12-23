"""Application settings. Everything tweakable lives here or in environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "PawProof API"
    env: str = "development"
    database_url: str = "postgresql+psycopg://pawproof:pawproof@localhost:5432/pawproof"
    secret_key: str = "dev-insecure-secret-change-me-in-production"
    session_cookie: str = "pawproof_session"
    csrf_cookie: str = "pawproof_csrf"
    cookie_secure: bool = False
    session_max_age_seconds: int = 60 * 60 * 24 * 7
    bcrypt_rounds: int = 12

    media_root: Path = BACKEND_ROOT / "var" / "media"
    max_upload_bytes: int = 8 * 1024 * 1024
    max_images_per_campaign: int = 6
    reencode_max_dimension: int = 2000

    # Integrity thresholds (flag only, never automatic decisions)
    phash_reuse_threshold: int = 4
    visual_similarity_threshold: float = 0.93
    aspect_ratio_tolerance: float = 0.12
    totals_tolerance_rm: float = 0.5
    tamper_model_threshold: float = 0.9

    # Sandbox payments only. There is no real payment provider integration.
    sandbox_payments: bool = True
    sandbox_max_donation_rm: float = 50000.0

    # Rate limits (requests per minute per client IP)
    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 20
    rate_limit_general_per_minute: int = 240

    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    demo_mode: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
