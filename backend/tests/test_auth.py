from app.core.rate_limit import SlidingWindowLimiter
from app.db.session import SessionLocal
from app.models import AuditLog
from tests.conftest import make_user


def test_csrf_required_for_mutations(api):
    r = api.client.post(
        "/api/auth/register",
        json={"email": "nocsrf@example.com", "name": "No CSRF", "password": "Password123!"},
    )
    assert r.status_code == 403


def test_register_login_me_logout(api):
    user = api.register("rescuer@example.com", "Aisyah Demo")
    assert user["role"] == "rescuer"
    assert api.get("/api/auth/me").status_code == 200
    assert api.post("/api/auth/logout").status_code == 200
    assert api.get("/api/auth/me").status_code == 401

    bad = api.login("rescuer@example.com", "wrong-password")
    assert bad.status_code == 401
    ok = api.login("rescuer@example.com", "Password123!")
    assert ok.status_code == 200
    assert ok.json()["email"] == "rescuer@example.com"

    # Self-registration cannot choose a privileged role.
    r = api.post(
        "/api/auth/register",
        json={
            "email": "sneaky@example.com",
            "name": "Sneaky",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert r.status_code == 201
    assert r.json()["role"] == "rescuer"


def test_duplicate_email_rejected(api):
    api.register("dup@example.com")
    r = api.post(
        "/api/auth/register",
        json={"email": "DUP@example.com", "name": "Dup", "password": "Password123!"},
    )
    assert r.status_code == 409


def test_role_gating(api):
    api.register("plain@example.com")
    assert api.get("/api/review/queue").status_code == 403
    assert api.get("/api/admin/users").status_code == 403
    api.post("/api/auth/logout")

    make_user("reviewer@example.com", "reviewer")
    assert api.login("reviewer@example.com", "Password123!").status_code == 200
    assert api.get("/api/review/queue").status_code == 200
    assert api.get("/api/admin/users").status_code == 403
    api.post("/api/auth/logout")

    make_user("admin@example.com", "admin")
    assert api.login("admin@example.com", "Password123!").status_code == 200
    assert api.get("/api/admin/users").status_code == 200


def test_admin_can_change_role_and_audit(api):
    admin = make_user("admin@example.com", "admin", "Admin User")
    target = make_user("target@example.com", "rescuer", "Target User")
    api.post("/api/auth/logout")
    assert api.login("admin@example.com", "Password123!").status_code == 200
    r = api.patch(f"/api/admin/users/{target.id}/role", json={"role": "reviewer"})
    assert r.status_code == 200
    assert r.json()["role"] == "reviewer"

    r = api.patch(f"/api/admin/users/{admin.id}/role", json={"role": "rescuer"})
    assert r.status_code == 400

    audit = api.get("/api/admin/audit").json()
    assert any(entry["action"] == "user_role_changed" for entry in audit)

    db = SessionLocal()
    try:
        entry = (
            db.query(AuditLog)
            .filter(AuditLog.action == "user_role_changed", AuditLog.entity_id == target.id)
            .first()
        )
        assert entry is not None
        assert entry.actor_id == admin.id
    finally:
        db.close()


def test_rate_limiter_window():
    limiter = SlidingWindowLimiter()
    for _ in range(3):
        allowed, retry = limiter.allow("ip:test", limit=3, window_seconds=60)
        assert allowed and retry == 0
    allowed, retry = limiter.allow("ip:test", limit=3, window_seconds=60)
    assert not allowed
    assert retry >= 1
    limiter.reset()
    assert limiter.allow("ip:test", limit=3, window_seconds=60)[0]
