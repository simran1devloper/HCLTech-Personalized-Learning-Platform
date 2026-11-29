import pytest
import sqlalchemy as sa

from app.core.container import get_container
from app.core.exceptions import ConflictError
from app.domains.admin.users import ANONYMISED, OWNED, UserAdmin
from app.infrastructure.database import tables as T
from app.infrastructure.database.content_history_store import ContentHistoryStore


def test_every_column_that_points_at_a_user_is_handled_by_deletion():
    pointing = {(t.name, c.name) for t in T.metadata.sorted_tables for c in t.columns
                if c.name in ("user_id", "learner_id", "requested_by", "created_by", "granted_by")}
    handled = {(t.name, col) for t, col in (*OWNED, *ANONYMISED)}
    assert pointing == handled, f"not handled: {pointing - handled}; unknown: {handled - pointing}"


def _activity(client, who):
    """Create records in many places through the public API."""
    h = who.headers
    assert client.post("/api/v1/goals", json={"role_slug": "ai-engineer", "hours_per_week": 5}, headers=h).status_code == 201
    a = client.post("/api/v1/assessments", json={"skill": "python", "n_questions": 5}, headers={**h, "X-Idempotency-Key": "k-" + who.id[:12]}).json()
    answers = {q["question_id"]: 0 for q in a["questions"]}
    assert client.post(f"/api/v1/assessments/{a['assessment_id']}/submit", json={"answers": answers}, headers=h).status_code == 200
    assert client.post("/api/v1/roadmaps/generate", json={"role_slug": "ai-engineer", "hours_per_week": 5}, headers=h).is_success
    assert client.post("/api/v1/tutor/conversations", json={"title": "Mine"}, headers=h).is_success
    db = get_container().store.db
    with db.begin() as c:
        c.execute(sa.insert(T.learning_history).values(id="h-" + who.id, user_id=who.id, topic="Python", score=5, level="Intermediate", created_at="2026-01-01T00:00:00+00:00"))
    ContentHistoryStore(db)  # sessions are created through the study routes; inserted directly to avoid a model call
    with db.begin() as c:
        now = T.utcnow()
        c.execute(sa.insert(T.content_sessions).values(id="s-" + who.id[:30], user_id=who.id, title="t", topic="Python", normalized_topic="python", learning_level="Beginner",
                                                       metadata={}, context={}, created_at=now, updated_at=now))


def _rows(who_id):
    db = get_container().store.db
    with db.begin() as c:
        return {f"{t.name}.{col}": c.execute(sa.select(sa.func.count()).select_from(t).where(t.c[col] == who_id)).scalar_one() for t, col in OWNED}


def test_permanent_deletion_removes_the_learner_and_nothing_else(client, account):
    admin, gone, kept = account("Admin A", "admin"), account("Gone Learner"), account("Kept Learner")
    _activity(client, gone)
    _activity(client, kept)
    client.get(f"/api/v1/admin/users/{gone.id}/performance", headers=admin.headers)       # leaves an audit row naming the learner
    before_kept = _rows(kept.id)
    assert sum(1 for v in _rows(gone.id).values() if v) >= 8

    wrong = client.request("DELETE", f"/api/v1/admin/users/{gone.id}", json={"confirm_email": kept.email}, headers=admin.headers)
    assert wrong.status_code == 422 and _rows(gone.id)["learning_goals.learner_id"] == 1
    assert client.request("DELETE", f"/api/v1/admin/users/{gone.id}", json={"confirm_email": gone.email.upper()}, headers=admin.headers).status_code == 204

    assert not any(_rows(gone.id).values()), _rows(gone.id)
    assert _rows(kept.id) == before_kept
    db = get_container().store.db
    with db.begin() as c:
        assert c.execute(sa.select(sa.func.count()).select_from(T.users).where(T.users.c.id == gone.id)).scalar_one() == 0
        log = [dict(r._mapping) for r in c.execute(sa.select(T.audit_log))]
    assert any(r["action"] == "user.delete" for r in log)
    assert gone.id not in str(log) and gone.email not in str(log)
    assert client.get("/api/v1/goals", headers=gone.headers).status_code == 401
    assert gone.login().status_code == 401
    assert client.post("/auth/register", json={"name": "Back Again", "email": gone.email, "password": "Passw0rd!123"}).status_code == 201


def test_self_protection_and_the_last_admin(client, account):
    admin, other = account("Admin A", "admin"), account("Admin B", "admin")
    base = f"/api/v1/admin/users/{admin.id}"
    assert client.patch(base, json={"status": "disabled"}, headers=admin.headers).status_code == 409
    assert client.delete(f"{base}/roles/admin", headers=admin.headers).status_code == 409
    assert client.request("DELETE", base, json={"confirm_email": admin.email}, headers=admin.headers).status_code == 409
    assert client.delete(f"/api/v1/admin/users/{other.id}/roles/admin", headers=admin.headers).status_code == 200
    db = get_container().store.db
    for attempt in (lambda u: u.revoke("someone-else", admin.id, "admin"), lambda u: u.set_status("someone-else", admin.id, "disabled"),
                    lambda u: u.delete("someone-else", admin.id, admin.email)):
        with pytest.raises(ConflictError, match="last active administrator"):
            attempt(UserAdmin(db))


def test_search_filter_roles_and_audit_trail(client, account):
    admin, person = account("Admin A", "admin"), account("Priya Search")
    h = admin.headers
    found = client.get("/api/v1/admin/users?q=priya", headers=h).json()
    assert found["total"] == 1 and found["items"][0]["roles"] == ["learner"] and "password_hash" not in str(found)
    assert client.put(f"/api/v1/admin/users/{person.id}/roles/reviewer", headers=h).json()["roles"] == ["learner", "reviewer"]
    assert [u["id"] for u in client.get("/api/v1/admin/users?role=reviewer", headers=h).json()["items"]] == [person.id]
    assert client.put(f"/api/v1/admin/users/{person.id}/roles/owner", headers=h).status_code == 422
    client.delete(f"/api/v1/admin/users/{person.id}/roles/reviewer", headers=h)
    client.patch(f"/api/v1/admin/users/{person.id}", json={"status": "disabled"}, headers=h)
    assert client.get("/api/v1/admin/users?status=disabled", headers=h).json()["total"] == 1
    detail = client.get(f"/api/v1/admin/users/{person.id}", headers=h).json()
    assert detail["status"] == "disabled" and detail["counts"]["assessments_completed"] == 0
    log = client.get("/api/v1/admin/audit", headers=h).json()
    assert [r["action"] for r in log["items"]][:3] == ["user.disable", "role.revoke", "role.grant"]
    assert log["items"][0]["actor_name"] == "Admin A" and person.email not in str(log)
