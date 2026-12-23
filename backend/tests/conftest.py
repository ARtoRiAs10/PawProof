from __future__ import annotations

import io
import os
import shutil
import sys
from pathlib import Path

import pytest

MEDIA_ROOT = Path("/tmp/pawproof-test-media")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://pawproof:pawproof@localhost:5432/pawproof_test"
)
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["MEDIA_ROOT"] = str(MEDIA_ROOT)
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["ENV"] = "test"
os.environ["DEMO_MODE"] = "true"

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pawproof_ml.synthetic import image_to_bytes, render_bill

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Base, User


class Api:
    """Thin TestClient wrapper that keeps the CSRF token in sync."""

    def __init__(self):
        self.client = TestClient(app)
        self.csrf = ""

    def refresh_csrf(self) -> None:
        r = self.client.get("/api/auth/csrf")
        assert r.status_code == 200
        self.csrf = r.json()["csrf_token"]

    def headers(self) -> dict:
        return {"X-CSRF-Token": self.csrf}

    def get(self, url, **kw):
        return self.client.get(url, **kw)

    def post(self, url, **kw):
        headers = {**self.headers(), **kw.pop("headers", {})}
        return self.client.post(url, headers=headers, **kw)

    def patch(self, url, **kw):
        headers = {**self.headers(), **kw.pop("headers", {})}
        return self.client.patch(url, headers=headers, **kw)

    def put(self, url, **kw):
        headers = {**self.headers(), **kw.pop("headers", {})}
        return self.client.put(url, headers=headers, **kw)

    def delete(self, url, **kw):
        headers = {**self.headers(), **kw.pop("headers", {})}
        return self.client.delete(url, headers=headers, **kw)

    def register(self, email: str, name: str = "Test Rescuer", password: str = "Password123!"):
        r = self.post(
            "/api/auth/register",
            json={"email": email, "name": name, "password": password},
        )
        assert r.status_code == 201, r.text
        return r.json()

    def login(self, email: str, password: str = "Password123!"):
        r = self.post("/api/auth/login", json={"email": email, "password": password})
        return r


@pytest.fixture()
def api():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    if MEDIA_ROOT.exists():
        shutil.rmtree(MEDIA_ROOT)
    MEDIA_ROOT.mkdir(parents=True)
    a = Api()
    a.refresh_csrf()
    yield a
    a.client.close()


def make_user(email: str, role: str, name: str = "Staff User", password: str = "Password123!") -> User:
    db = SessionLocal()
    try:
        user = User(
            email=email,
            name=name,
            role=role,
            password_hash=hash_password(password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def pet_jpeg(seed: int = 1, exif: bool = False) -> bytes:
    rng_seed = seed
    img = Image.new("RGB", (640, 480), (240 - seed * 7 % 80, 200, 170 + seed * 11 % 60))
    for x in range(0, 640, 40):
        for y in range(0, 480, 40):
            if (x // 40 + y // 40 + rng_seed) % 3 == 0:
                img.paste((90, 60, 50), (x, y, x + 30, y + 30))
    buf = io.BytesIO()
    kwargs = {}
    if exif:
        exif_img = Image.Exif()
        exif_img[0x010F] = "DemoCam"
        exif_img[0x0131] = "PawProofTestEditor"
        kwargs["exif"] = exif_img
    img.save(buf, format="JPEG", quality=90, **kwargs)
    return buf.getvalue()


MOCHI_ITEMS = [
    ("Consultation", 45.0),
    ("Blood test (CBC)", 85.0),
    ("X-ray", 120.0),
    ("IV drip", 60.0),
    ("Antibiotics", 38.0),
]


def bill_jpeg(seed: int = 11, items=None, total=None, name: str = "Mochi") -> bytes:
    if items is None:
        items = MOCHI_ITEMS
    if total is None and items == MOCHI_ITEMS:
        total = 348.0
    img = render_bill(seed, items=items, total=total, pet_name=name)
    return image_to_bytes(img, quality=88)


def upload_campaign(
    api: Api,
    *,
    pet_name: str = "Mochi",
    goal_rm: float = 450.0,
    image_override: bytes | None = None,
    bill_bytes: bytes | None = None,
    corrected_items: list[dict] | None = None,
    corrected_total: float | None = None,
    story: str | None = None,
) -> int:
    r = api.post(
        "/api/campaigns",
        json={
            "pet_name": pet_name,
            "species": "Cat",
            "breed": "Domestic Shorthair",
            "pet_age": "2 years",
            "story": story
            or "Mochi was found limping behind a wet market and needs vet care urgently. Demo story text for tests.",
            "vet_clinic": "Demo Vet Clinic",
            "goal_rm": goal_rm,
        },
    )
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    img = image_override if image_override is not None else pet_jpeg(1)
    r = api.post(
        f"/api/campaigns/{cid}/images",
        files={"file": ("pet.jpg", img, "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    r = api.post(
        f"/api/campaigns/{cid}/bill",
        files={"file": ("bill.jpg", bill_bytes if bill_bytes is not None else bill_jpeg(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    bill = r.json()
    items = corrected_items
    if items is None:
        items = bill["ocr_items"]
    total_val = corrected_total
    if total_val is None:
        total_val = bill["ocr_total_rm"]
    r = api.patch(
        f"/api/campaigns/{cid}/bill",
        json={"corrected_items": items, "corrected_total_rm": total_val, "confirmed": True},
    )
    assert r.status_code == 200, r.text
    return cid


def submit_campaign(api: Api, cid: int):
    return api.post(f"/api/campaigns/{cid}/submit")
