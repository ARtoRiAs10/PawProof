from pawproof_ml.synthetic import (
    alter_bill,
    bytes_to_image,
    image_to_bytes,
    render_bill,
)

from tests.conftest import bill_jpeg, make_user, pet_jpeg, submit_campaign, upload_campaign


def _login_reviewer(api):
    api.post("/api/auth/logout")
    make_user("reviewer@example.com", "reviewer")
    api.login("reviewer@example.com", "Password123!")


def test_clean_campaign_has_no_findings(api):
    api.register("rescuer@example.com")
    cid = upload_campaign(api)
    r = submit_campaign(api, cid)
    assert r.status_code == 200
    body = r.json()
    assert body["findings"] == []
    assert body["risk_level"] == "none"


def test_totals_mismatch_and_goal_below_bill_flagged(api):
    api.register("rescuer@example.com")
    items = [{"description": "Consultation", "amount": 50.0}, {"description": "X-ray", "amount": 120.0}]
    # Rescuer confirms items summing to 170 but a total of 400, and goal below total.
    cid = upload_campaign(
        api,
        goal_rm=300.0,
        bill_bytes=bill_jpeg(13, items=[("Consultation", 50.0), ("X-ray", 120.0)], total=400.0),
        corrected_items=items,
        corrected_total=400.0,
    )
    body = submit_campaign(api, cid).json()
    types = {f["check_type"]: f for f in body["findings"]}
    assert "totals_mismatch" in types
    assert types["totals_mismatch"]["severity"] == "high"
    assert "RM 170.00" in types["totals_mismatch"]["message"]
    assert "goal_below_bill" in types
    assert body["risk_level"] == "high"
    # Flag only: campaign is submitted, not approved.
    assert body["status"] == "submitted"


def test_reused_image_and_near_duplicate_flagged(api):
    api.register("owner1@example.com")
    cid1 = upload_campaign(api, pet_name="Mochi", image_override=pet_jpeg(5))
    submit_campaign(api, cid1)
    api.post("/api/auth/logout")

    api.register("owner2@example.com")
    # Exact reused bytes.
    cid2 = upload_campaign(api, pet_name="Biscuit", image_override=pet_jpeg(5))
    body2 = submit_campaign(api, cid2).json()
    assert any(f["check_type"] == "reused_image" and f["severity"] == "high" for f in body2["findings"])

    # Near duplicate: same image with different encoding/size.
    import io

    from PIL import Image

    img = Image.open(io.BytesIO(pet_jpeg(9)))
    img = img.resize((480, 360))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    api.post("/api/auth/logout")
    api.register("owner3@example.com")
    cid3 = upload_campaign(api, pet_name="Coco", image_override=buf.getvalue())
    body3 = submit_campaign(api, cid3).json()
    assert any(f["check_type"] in ("reused_image", "near_duplicate_image") for f in body3["findings"])


def test_altered_bill_gets_editing_signal(api):
    import io

    from PIL import Image

    api.register("rescuer@example.com")
    items = [("Consultation", 50.0), ("X-ray", 120.0), ("IV drip", 60.0)]
    base = render_bill(14, items=items, total=230.0)
    altered = alter_bill(bytes_to_image(image_to_bytes(base, quality=95)), 14)
    exif = Image.Exif()
    exif[0x0131] = "DemoEditor 1.0"
    buf = io.BytesIO()
    altered.save(buf, format="JPEG", quality=82, exif=exif)
    altered_bytes = buf.getvalue()
    cid = upload_campaign(
        api,
        bill_bytes=altered_bytes,
        corrected_items=[{"description": d, "amount": a} for d, a in items],
        corrected_total=230.0,
    )
    body = submit_campaign(api, cid).json()
    editing = [f for f in body["findings"] if f["check_type"] == "editing_signal"]
    assert editing, body["findings"]
    assert editing[0]["severity"] == "medium"
    assert any("DemoEditor 1.0" in r for r in editing[0]["details"]["reasons"])
    # The stored original derivative has EXIF stripped even though the signal was recorded.
    from app.services import storage
    from app.services.images import has_metadata

    bill_files = list((storage._root() / "campaigns" / str(cid)).glob("bill-original-*.jpg"))
    assert bill_files and not has_metadata(bill_files[0].read_bytes())
    assert body["status"] == "submitted"


def test_findings_visible_to_reviewer_queue_sorted_by_risk(api):
    api.register("rescuer@example.com")
    cid_clean = upload_campaign(api, pet_name="Clean", image_override=pet_jpeg(21), bill_bytes=bill_jpeg(21))
    submit_campaign(api, cid_clean)
    cid_bad = upload_campaign(
        api,
        pet_name="Risky",
        image_override=pet_jpeg(22),
        bill_bytes=bill_jpeg(22),
        corrected_items=[{"description": "Consultation", "amount": 10.0}],
        corrected_total=500.0,
    )
    submit_campaign(api, cid_bad)
    _login_reviewer(api)
    queue = api.get("/api/review/queue").json()
    assert queue[0]["id"] == cid_bad
    assert queue[0]["risk_level"] == "high"
    detail = api.get(f"/api/review/campaigns/{cid_bad}").json()
    assert any(f["check_type"] == "totals_mismatch" for f in detail["findings"])
