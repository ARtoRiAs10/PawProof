from tests.conftest import make_user, submit_campaign, upload_campaign


def test_submit_requires_complete_fields(api):
    api.register("rescuer@example.com")
    cid = api.post("/api/campaigns", json={"pet_name": "Mochi"}).json()["id"]
    r = submit_campaign(api, cid)
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert "Story" in detail and "bill" in detail.lower()


def test_ownership_isolation(api):
    api.register("owner@example.com")
    cid = upload_campaign(api)
    api.post("/api/auth/logout")

    api.register("other@example.com")
    assert api.get(f"/api/campaigns/{cid}").status_code == 404
    assert api.patch(f"/api/campaigns/{cid}", json={"pet_name": "Hacked"}).status_code == 403
    r = submit_campaign(api, cid)
    assert r.status_code == 403
    assert api.get(f"/api/files/campaigns/{cid}/bill/redacted").status_code == 404


def test_full_review_workflow_and_audit(api):
    api.register("rescuer@example.com", "Aisyah Demo")
    cid = upload_campaign(api)
    r = submit_campaign(api, cid)
    assert r.status_code == 200, r.text
    campaign = r.json()
    assert campaign["status"] == "submitted"
    # Verified totals match OCR total, so no mismatch flag.
    assert all(f["check_type"] not in ("totals_mismatch",) for f in campaign["findings"])
    assert campaign["status"] != "approved"

    # Public page is not available before approval.
    assert api.get("/api/public/campaigns/" + campaign["slug"]).status_code == 404

    api.post("/api/auth/logout")
    reviewer = make_user("reviewer@example.com", "reviewer", "Daniel Demo")
    assert api.login("reviewer@example.com", "Password123!").status_code == 200
    queue = api.get("/api/review/queue").json()
    assert [c["id"] for c in queue] == [cid]
    assert queue[0]["rescuer_name"] == "Aisyah Demo"

    detail = api.get(f"/api/review/campaigns/{cid}")
    assert detail.status_code == 200
    assert detail.json()["bill"]["redacted_image_url"]

    # Reject/request_info need a reason.
    assert api.post(f"/api/review/campaigns/{cid}/decision", json={"action": "reject", "reason": ""}).status_code == 422

    # Ask for more information.
    r = api.post(
        f"/api/review/campaigns/{cid}/decision",
        json={"action": "request_info", "reason": "Please upload a clearer photo of the bill."},
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "needs_info"
    assert r.json()["review_actions"][-1]["action"] == "request_info"
    # Cannot review an already-decided campaign again until resubmitted.
    assert api.post(f"/api/review/campaigns/{cid}/decision", json={"action": "approve"}).status_code == 409

    # Rescuer edits and resubmits.
    api.post("/api/auth/logout")
    assert api.login("rescuer@example.com", "Password123!").status_code == 200
    assert api.patch(f"/api/campaigns/{cid}", json={"story": "Updated story with more detail about Mochi's treatment and recovery plan at the clinic."}).status_code == 200
    assert submit_campaign(api, cid).status_code == 200

    # Reviewer approves.
    api.post("/api/auth/logout")
    assert api.login("reviewer@example.com", "Password123!").status_code == 200
    assert len(api.get("/api/review/queue").json()) == 1
    r = api.post(
        f"/api/review/campaigns/{cid}/decision",
        json={"action": "approve", "reason": "Bill and story verified."},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "approved"
    assert body["public_at"] is not None
    actions = [a["action"] for a in body["review_actions"]]
    assert actions == ["request_info", "approve"]
    audit_actions = [a["action"] for a in body["audit_logs"]]
    assert "campaign_created" in audit_actions
    assert "review_request_info" in audit_actions
    assert "review_approve" in audit_actions
    assert all(a["reviewer_name"] == "Daniel Demo" for a in body["review_actions"])

    # Now public.
    assert api.get("/api/review/queue").json() == []
    api.post("/api/auth/logout")
    pub = api.get("/api/public/campaigns/" + body["slug"])
    assert pub.status_code == 200
    assert pub.json()["pet_name"] == "Mochi"
    assert len(pub.json()["cost_breakdown"]) == 5


def test_rejected_campaign_not_public(api):
    api.register("rescuer@example.com")
    cid = upload_campaign(api)
    campaign = submit_campaign(api, cid).json()
    api.post("/api/auth/logout")
    make_user("reviewer@example.com", "reviewer")
    api.login("reviewer@example.com", "Password123!")
    r = api.post(
        f"/api/review/campaigns/{cid}/decision",
        json={"action": "reject", "reason": "Bill appears altered."},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"
    api.post("/api/auth/logout")
    assert api.get("/api/public/campaigns/" + campaign["slug"]).status_code == 404


def test_draft_cannot_be_edited_after_submit(api):
    api.register("rescuer@example.com")
    cid = upload_campaign(api)
    submit_campaign(api, cid)
    r = api.patch(f"/api/campaigns/{cid}", json={"goal_rm": 999})
    assert r.status_code == 409
