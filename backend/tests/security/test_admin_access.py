"""Who may reach the admin API, and which sign-ins stop working. Routes are read from the application, so new ones are covered automatically."""
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from jose import jwt

from app.core.config import get_settings
from app.infrastructure.database.roles import RoleRepository

STAFF_AREAS = ("/api/v1/admin/skills", "/api/v1/admin/career-roles", "/api/v1/admin/questions", "/api/v1/admin/courses", "/api/v1/admin/performance", "/api/v1/admin/submissions")
SAMPLE = "your-super-secret-jwt-key-change-this-in-production"


def admin_routes():
    import main
    return [(method.upper(), path) for path, ops in main.app.openapi()["paths"].items() if path.startswith("/api/v1/admin") for method in ops]


def call(client, method, path, headers=None):
    url = re.sub(r"\{role\}", "reviewer", path).replace("{decision}", "approve")
    url = re.sub(r"\{[^}]+\}", "missing-id", url)
    return client.request(method, url, headers=headers, json={} if method in ("POST", "PUT", "PATCH", "DELETE") else None)


def test_every_admin_route_enforces_the_access_role(client, account):
    admin, reviewer, learner = account("Admin A", "admin"), account("Review R", "reviewer"), account("Learner L")
    routes = admin_routes()
    assert len(routes) >= 25
    for method, path in routes:
        label = f"{method} {path}"
        staff_area = path.startswith(STAFF_AREAS) or path.endswith("/performance")     # one learner's figures
        assert call(client, method, path).status_code == 401, label
        assert call(client, method, path, learner.headers).status_code == 403, label
        reviewer_status = call(client, method, path, reviewer.headers).status_code
        assert (reviewer_status not in (401, 403)) if staff_area else (reviewer_status == 403), f"{label}: reviewer got {reviewer_status}"
        assert call(client, method, path, admin.headers).status_code not in (401, 403, 500), label


def test_a_removed_role_stops_working_at_once(client, account):
    from app.core.container import get_container
    admin = account("Admin A", "admin")
    assert client.get("/api/v1/admin/users", headers=admin.headers).status_code == 200
    RoleRepository(get_container().store.db).revoke(admin.id, "admin")
    assert client.get("/api/v1/admin/users", headers=admin.headers).status_code == 403


def test_me_reports_roles(client, account):
    admin, learner = account("Admin A", "admin"), account("Learner L")
    assert client.get("/auth/me", headers=admin.headers).json()["roles"] == ["admin", "learner"]
    assert client.get("/auth/me", headers=learner.headers).json()["roles"] == ["learner"]
    assert client.get("/auth/me").status_code == 401


def test_admin_screens_need_a_recent_sign_in(client, account):
    admin = account("Admin A", "admin")
    old = jwt.encode({"sub": admin.id, "ver": 0, "iat": int(time.time()) - 9 * 3600, "exp": int(time.time()) + 3600}, get_settings().SECRET_KEY, algorithm="HS256")
    h = {"Authorization": f"Bearer {old}"}
    r = client.get("/api/v1/admin/users", headers=h)
    assert r.status_code == 401 and r.json()["error"]["code"] == "admin_session_expired"
    assert client.get("/api/v1/goals", headers=h).status_code == 200          # ordinary screens are unaffected


def test_administration_is_off_while_the_secret_key_is_a_public_sample(client, account, monkeypatch):
    admin = account("Admin A", "admin")
    monkeypatch.setattr(get_settings(), "SECRET_KEY", SAMPLE)
    forged = jwt.encode({"sub": admin.id, "ver": 0, "iat": int(time.time()), "exp": int(time.time()) + 600}, SAMPLE, algorithm="HS256")
    r = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 403 and "SECRET_KEY" in r.json()["error"]["message"]


def test_production_refuses_sample_secrets(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ENVIRONMENT", "production")
    for weak in (SAMPLE, "change-this-secret-key-in-production", "short"):
        monkeypatch.setattr(s, "SECRET_KEY", weak)
        with pytest.raises(RuntimeError):
            s.assert_safe_for_environment()
    monkeypatch.setattr(s, "SECRET_KEY", "a-long-random-value-0123456789-abcdefghij")
    s.assert_safe_for_environment()


def test_disabled_account_is_rejected_everywhere_and_needs_a_new_sign_in_after_enabling(client, account):
    admin, learner = account("Admin A", "admin"), account("Learner L")
    assert client.get("/api/v1/goals", headers=learner.headers).status_code == 200          # cached as allowed
    assert client.patch(f"/api/v1/admin/users/{learner.id}", json={"status": "disabled"}, headers=admin.headers).status_code == 200
    for path in ("/api/v1/goals", "/learning/history", "/auth/me", "/api/v1/tutor/conversations", "/api/v1/assessments/generations/active"):
        assert client.get(path, headers=learner.headers).status_code == 401, path
    assert learner.login().status_code == 403
    assert client.post("/auth/login", json={"email": learner.email, "password": "wrong"}).status_code == 401      # status is not revealed
    client.patch(f"/api/v1/admin/users/{learner.id}", json={"status": "active"}, headers=admin.headers)
    assert client.get("/api/v1/goals", headers=learner.headers).status_code == 401          # the old token stays dead
    fresh = {"Authorization": f"Bearer {learner.login().json()['access_token']}"}
    assert client.get("/api/v1/goals", headers=fresh).status_code == 200


def test_sign_out_everywhere(client, account):
    admin, learner = account("Admin A", "admin"), account("Learner L")
    assert client.post(f"/api/v1/admin/users/{learner.id}/revoke-sessions", headers=admin.headers).status_code == 204
    assert client.get("/learning/history", headers=learner.headers).status_code == 401
    fresh = {"Authorization": f"Bearer {learner.login().json()['access_token']}"}
    assert client.get("/learning/history", headers=fresh).status_code == 200


def test_a_quiz_token_is_not_a_sign_in(client, account):
    learner = account("Learner L")
    quiz = jwt.encode({"sub": learner.id, "typ": "quiz", "exp": int(time.time()) + 600}, get_settings().SECRET_KEY, algorithm="HS256")
    for path in ("/api/v1/goals", "/learning/history"):
        assert client.get(path, headers={"Authorization": f"Bearer {quiz}"}).status_code == 401


def test_sign_in_attempts_are_limited(client, account, monkeypatch):
    learner = account("Learner L")
    monkeypatch.setattr(get_settings(), "AUTH_RATE_LIMIT_PER_MINUTE", 3)
    codes = [client.post("/auth/login", json={"email": learner.email, "password": "wrong"}).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    # changing the forwarded address does not give the same account more attempts
    assert client.post("/auth/login", json={"email": learner.email, "password": "wrong"}, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 429


def test_ai_generation_is_limited_per_learner(client, account, monkeypatch):
    learner = account("Learner L")
    monkeypatch.setattr(get_settings(), "GENERATION_RATE_LIMIT_PER_MINUTE", 1)
    codes = [client.post("/learning/generate-quiz", json={}, headers=learner.headers).status_code for _ in range(3)]
    assert codes == [422, 429, 429]


def test_registration_problems_are_not_server_errors(client):
    body = {"name": "a ", "email": "short@example.com", "password": "Passw0rd!123"}
    assert client.post("/auth/register", json=body).status_code == 422
    same = {"name": "Race Case", "email": "race@example.com", "password": "Passw0rd!123"}
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: client.post("/auth/register", json=same), range(6)))
    assert codes == [201, 409, 409, 409, 409, 409]


def test_unsigned_quiz_answers_are_refused_in_production(client, auth, monkeypatch):
    body = {"topic": "Python", "answers": {"1": "A"}, "questions": [{"id": 1, "question": "q?", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}, "correct_answer": "A"}]}
    monkeypatch.setattr(get_settings(), "ENVIRONMENT", "production")
    r = client.post("/learning/submit-quiz", json=body, headers=auth())
    assert r.status_code in (400, 422) and "score" not in r.json()
