from tests.conftest import make_user, submit_campaign, upload_campaign


def _approve(api, cid: int, reason: str = "Looks good"):
    api.post("/api/auth/logout")
    make_user(f"reviewer{api.client.cookies.get('x','')}@example.com".replace("@@", "@"), "reviewer")
    # Use a stable reviewer email per call by resetting DB user list check.


def test_public_campaign_sandbox_donations_and_updates(api):
    api.register("rescuer@example.com", "Aisyah Rahman")
    cid = upload_campaign(api, pet_name="Mochi", goal_rm=450.0)
    campaign = submit_campaign(api, cid).json()
    slug = campaign["slug"]
    api.post("/api/auth/logout")

    make_user("reviewer@example.com", "reviewer")
    api.login("reviewer@example.com", "Password123!")
    assert api.post(
        f"/api/review/campaigns/{cid}/decision",
        json={"action": "approve", "reason": "Verified."},
    ).status_code == 200
    api.post("/api/auth/logout")

    # Public list and detail (no login needed).
    cards = api.get("/api/public/campaigns").json()
    assert [c["slug"] for c in cards] == [slug]
    detail = api.get(f"/api/public/campaigns/{slug}").json()
    assert detail["pet_name"] == "Mochi"
    assert detail["rescuer_name"] == "Aisyah"
    assert detail["raised_rm"] == 0.0
    assert detail["sandbox_payments"] is True
    assert len(detail["cost_breakdown"]) == 5
    assert detail["progress_pct"] == 0.0

    # Sandbox payment is recorded and clearly labelled.
    r = api.post(f"/api/public/campaigns/{slug}/donate", json={"amount_rm": 100.0, "donor_name": "Aina"})
    assert r.status_code == 201, r.text
    pay = r.json()
    assert pay["sandbox"] is True
    assert "No real money" in pay["message"]
    assert pay["reference"].startswith("SBX-")
    assert pay["raised_rm"] == 100.0

    detail = api.get(f"/api/public/campaigns/{slug}").json()
    assert detail["raised_rm"] == 100.0
    assert detail["progress_pct"] == 22.2

    # Over-cap and invalid amounts rejected.
    assert api.post(f"/api/public/campaigns/{slug}/donate", json={"amount_rm": 0}).status_code == 422
    assert api.post(f"/api/public/campaigns/{slug}/donate", json={"amount_rm": -5}).status_code == 422
    assert api.post(f"/api/public/campaigns/{slug}/donate", json={"amount_rm": 999999}).status_code == 422

    # Public images work.
    img_url = detail["image_urls"][0]
    assert api.get(img_url).status_code == 200
    assert api.get(detail["bill_image_url"]).status_code == 200

    # Rescuer posts a donor update; it shows publicly.
    assert api.login("rescuer@example.com", "Password123!").status_code == 200
    r = api.post(
        f"/api/campaigns/{cid}/updates",
        json={"body": "Mochi had her X-ray today and is doing well. Thank you!"},
    )
    assert r.status_code == 201, r.text
    api.post("/api/auth/logout")
    updates = api.get(f"/api/public/campaigns/{slug}/updates").json()
    assert len(updates) == 1
    assert updates[0]["author_name"] == "Aisyah Rahman"


def test_other_rescuer_cannot_post_update(api):
    api.register("owner@example.com")
    cid = upload_campaign(api)
    submit_campaign(api, cid)
    api.post("/api/auth/logout")
    api.register("other@example.com")
    r = api.post(f"/api/campaigns/{cid}/updates", json={"body": "Hijack update"})
    assert r.status_code == 404


def test_health_endpoint(api):
    r = api.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["database"] == "ok"
    assert body["sandbox_payments"] is True
