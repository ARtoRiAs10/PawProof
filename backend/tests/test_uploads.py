import io

from PIL import Image

from app.services import storage
from app.services.images import has_metadata, process_upload
from tests.conftest import bill_jpeg, pet_jpeg, upload_campaign


def test_upload_strips_metadata_and_reencodes(api):
    api.register("rescuer@example.com")
    raw = pet_jpeg(1, exif=True)
    with Image.open(io.BytesIO(raw)) as img:
        assert len(img.getexif()) > 0

    cid = api.post("/api/campaigns", json={"pet_name": "Mochi"}).json()["id"]
    r = api.post(
        f"/api/campaigns/{cid}/images",
        files={"file": ("pet.jpg", raw, "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["mime"] == "image/jpeg"
    assert data["url"].endswith(f"/pet/{data['id']}")

    # Stored file has no EXIF/comment metadata and is a clean JPEG.
    files = list((storage._root() / "campaigns" / str(cid)).glob("*.jpg"))
    assert len(files) == 1
    stored = files[0].read_bytes()
    assert not has_metadata(stored)
    with Image.open(io.BytesIO(stored)) as img:
        assert img.format == "JPEG"


def test_rejects_non_images(api):
    api.register("rescuer@example.com")
    cid = api.post("/api/campaigns", json={"pet_name": "Mochi"}).json()["id"]
    r = api.post(
        f"/api/campaigns/{cid}/images",
        files={"file": ("evil.jpg", b"<script>alert(1)</script>", "image/jpeg")},
    )
    assert r.status_code == 422
    r = api.post(
        f"/api/campaigns/{cid}/images",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert r.status_code == 422


def test_process_upload_rejects_oversized(monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "max_upload_bytes", 100)
    import pytest

    from app.services.images import ImageValidationError

    with pytest.raises(ImageValidationError):
        process_upload(pet_jpeg(1))


def test_private_file_access_requires_owner_or_staff(api):
    api.register("owner@example.com")
    cid = upload_campaign(api)
    img_url = api.get(f"/api/campaigns/{cid}").json()["images"][0]["url"]
    r = api.get(img_url)
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert "no-store" in r.headers["cache-control"]

    api.post("/api/auth/logout")
    assert api.get(img_url).status_code == 401
    assert api.get(f"/api/files/campaigns/{cid}/bill/redacted").status_code == 401

    api.register("other@example.com")
    assert api.get(img_url).status_code == 404
    assert api.get(f"/api/files/campaigns/{cid}/bill/redacted").status_code == 404


def test_bill_ocr_redaction_and_confirmation(api):
    api.register("rescuer@example.com")
    cid = api.post("/api/campaigns", json={"pet_name": "Mochi"}).json()["id"]
    r = api.post(
        f"/api/campaigns/{cid}/bill",
        files={"file": ("bill.jpg", bill_jpeg(11), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    bill = r.json()
    # OCR read the line items and total from the synthetic bill.
    assert bill["ocr_total_rm"] == 348.0
    assert len(bill["ocr_items"]) == 5
    assert round(sum(i["amount"] for i in bill["ocr_items"]), 2) == 348.0
    assert bill["confirmed"] is False
    assert "owner_label" in bill["redacted_fields"]
    assert "phone" in bill["redacted_fields"]
    assert "email" in bill["redacted_fields"]

    # The displayed derivative is redacted: owner name/phone/email are not readable by OCR.
    red = api.get(f"/api/files/campaigns/{cid}/bill/redacted")
    assert red.status_code == 200
    from app.services.ocr import ocr_with_boxes

    ocr_text = ocr_with_boxes(red.content)["text"]
    assert "Tan Wei Ming" not in ocr_text
    assert "019-8812311" not in ocr_text
    assert "348.00" in ocr_text

    # Rescuer corrects a line item and confirms.
    corrected = [
        {"description": "Consultation", "amount": 45.0},
        {"description": "Blood test (CBC)", "amount": 85.0},
        {"description": "X-ray", "amount": 120.0},
        {"description": "IV drip", "amount": 60.0},
        {"description": "Antibiotics", "amount": 38.0},
    ]
    r = api.patch(
        f"/api/campaigns/{cid}/bill",
        json={"corrected_items": corrected, "corrected_total_rm": 348.0, "confirmed": True},
    )
    assert r.status_code == 200
    assert r.json()["confirmed"] is True
    assert r.json()["corrected_total_rm"] == 348.0
    assert api.get(f"/api/campaigns/{cid}").json()["bill_total_rm"] == 348.0

    # Confirming with no data is rejected.
    cid2 = api.post("/api/campaigns", json={"pet_name": "Luna"}).json()["id"]
    api.post(f"/api/campaigns/{cid2}/bill", files={"file": ("bill.jpg", bill_jpeg(12), "image/jpeg")})
    r = api.patch(
        f"/api/campaigns/{cid2}/bill",
        json={"corrected_items": [], "corrected_total_rm": None, "confirmed": True},
    )
    assert r.status_code == 422
