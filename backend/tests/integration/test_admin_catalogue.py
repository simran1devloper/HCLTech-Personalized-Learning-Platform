import pytest
import sqlalchemy as sa

from app.core.config import get_settings
from app.core.container import get_container, reset_container
from app.infrastructure.database import tables as T

A = "/api/v1/admin"


@pytest.fixture
def persistent(tmp_path, monkeypatch):
    """A database file, so the application can be 'restarted' (container rebuilt, seeding run again)."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "admin.db"))
    get_settings.cache_clear()
    reset_container()
    yield reset_container
    reset_container()
    monkeypatch.undo()
    get_settings.cache_clear()


def skills(client, h, q):
    return {s["name"]: s for s in client.get(f"{A}/skills", params={"q": q, "limit": 500}, headers=h).json()["items"]}


def test_staff_changes_and_deletions_survive_a_restart(persistent, client, account):
    admin = account("Admin A", "admin")
    h = admin.headers
    allskills = {s["name"]: s for s in client.get(f"{A}/skills?limit=500", headers=h).json()["items"]}
    # edit a built-in skill: rename, drop its aliases; remove one built-in prerequisite
    edited = next(s for s in allskills.values() if s["aliases"] and s["prerequisites"])
    gone_pre = edited["prerequisites"][0]
    r = client.patch(f"{A}/skills/{edited['skill_id']}", json={"name": "Renamed By Staff", "aliases": ["staff-only-name"], "difficulty": 5}, headers=h)
    assert r.status_code == 200, r.text
    assert client.delete(f"{A}/skills/{edited['skill_id']}/prerequisites/{gone_pre['skill_id']}", headers=h).status_code == 204
    # delete a built-in skill nothing refers to (after freeing it from prerequisite lists and roles if needed)
    made = client.post(f"{A}/skills", json={"name": "Temporary Skill"}, headers=h).json()
    assert client.delete(f"{A}/skills/{made['skill_id']}", headers=h).status_code == 204
    # edit one built-in role, delete another
    roles = client.get(f"{A}/career-roles", headers=h).json()["items"]
    assert len(roles) == 10
    first, second = roles[0], roles[1]
    assert client.patch(f"{A}/career-roles/{first['slug']}", json={"title": "Edited Title"}, headers=h).status_code == 200
    assert client.delete(f"{A}/career-roles/{second['slug']}", headers=h).json() == {"result": "deleted"}
    # edit a seed question, and force the seeding loop to run again by deleting a different one
    qs = client.get(f"{A}/questions?source=seed&limit=2", headers=h).json()["items"]
    q = client.patch(f"{A}/questions/{qs[0]['id']}", json={"question_text": "Which statement about this concept is the accurate one here?"}, headers=h)
    assert q.status_code == 200 and q.json()["version"] == 2
    db = get_container().store.db
    with db.begin() as c:
        c.execute(sa.delete(T.assessment_question_bank).where(T.assessment_question_bank.c.id == qs[1]["id"]))
        total = c.execute(sa.select(sa.func.count()).select_from(T.assessment_question_bank)).scalar_one()

    persistent()                                          # restart: migrations and seeding run again
    after = {s["name"]: s for s in client.get(f"{A}/skills?limit=500", headers=h).json()["items"]}
    mine = after["Renamed By Staff"]
    assert mine["difficulty"] == 5 and set(mine["aliases"]) == {"staff-only-name", "Renamed By Staff"}
    assert gone_pre["skill_id"] not in {p["skill_id"] for p in mine["prerequisites"]}
    assert "Temporary Skill" not in after and edited["name"] not in after
    now = {r["slug"]: r for r in client.get(f"{A}/career-roles", headers=h).json()["items"]}
    assert now[first["slug"]]["title"] == "Edited Title" and second["slug"] not in now
    assert client.get(f"{A}/questions/{qs[0]['id']}", headers=h).json()["question_text"].startswith("Which statement about this")
    with get_container().store.db.begin() as c:
        assert c.execute(sa.select(sa.func.count()).select_from(T.assessment_question_bank)).scalar_one() == total + 1     # only the removed one returned


def test_a_deleted_built_in_skill_stays_deleted(persistent, client, account):
    h = account("Admin A", "admin").headers
    client.get(f"{A}/skills", headers=h)
    c = get_container()
    target = c.registry.resolve("Python", 1.0)
    blocked = client.delete(f"{A}/skills/{target.skill_id}", headers=h)
    assert blocked.status_code == 409 and blocked.json()["error"]["details"]["usage"]["questions"] > 0
    spare = next(s for s in c.registry.repo.list(limit=500)[0] if not _used(s.skill_id))
    assert client.delete(f"{A}/skills/{spare.skill_id}", headers=h).status_code == 204
    persistent()
    assert client.get(f"{A}/skills", params={"q": spare.name}, headers=h).status_code == 200
    assert get_container().registry.repo.get_by_slug(spare.slug) is None


def _used(skill_id):
    from app.domains.admin.catalogue import CatalogueAdmin
    return CatalogueAdmin(get_container()).usage(skill_id)


def test_skill_rules(client, account):
    reviewer = account("Review R", "reviewer")
    h = reviewer.headers
    new = client.post(f"{A}/skills", json={"name": "Zig Language", "category": "languages", "aliases": ["ziglang"]}, headers=h)
    assert new.status_code == 201
    zig = new.json()["skill_id"]
    assert client.post(f"{A}/skills", json={"name": "ziglang"}, headers=h).status_code == 409
    assert client.patch(f"{A}/skills/{zig}", json={"aliases": ["python"]}, headers=h).status_code == 409
    py = skills(client, h, "Python")["Python"]["skill_id"]
    assert client.put(f"{A}/skills/{zig}/prerequisites/{py}", json={"min_proficiency": 3}, headers=h).status_code == 204
    cycle = client.put(f"{A}/skills/{py}/prerequisites/{zig}", json={}, headers=h)
    assert cycle.status_code == 422 and cycle.json()["error"]["code"] == "dependency_cycle"
    assert client.delete(f"{A}/skills/{zig}", headers=h).status_code == 204          # its own prerequisite list goes with it
    # a deprecated skill cannot start new work
    assert client.patch(f"{A}/skills/{py}", json={"status": "deprecated"}, headers=h).status_code == 200
    learner = account("Learner L")
    assert client.post("/api/v1/assessments", json={"skill": py, "n_questions": 5}, headers=learner.headers).status_code == 409
    assert client.post("/api/v1/diagnostic-study/start", json={"topic": "Python", "question_count": 5}, headers=learner.headers).status_code == 409


def test_merging_a_proposed_skill_keeps_learner_records(client, account):
    reviewer, learner = account("Review R", "reviewer"), account("Learner L")
    h = reviewer.headers
    dup = client.post(f"{A}/skills", json={"name": "Pythonic Coding", "status": "proposed"}, headers=h).json()["skill_id"]
    py = skills(client, h, "Python")["Python"]["skill_id"]
    client.post(f"/api/v1/skills/{dup}/evidence", json={"kind": "project", "score": 0.8, "difficulty": 3, "source_id": "repo/1"}, headers=learner.headers)
    assert client.post(f"{A}/skills/{py}/merge", json={"into": dup}, headers=h).status_code == 409       # only proposed skills merge
    r = client.post(f"{A}/skills/{dup}/merge", json={"into": py}, headers=h)
    assert r.status_code == 200, r.text
    assert "Pythonic Coding" in r.json()["aliases"]
    evidence = get_container().store.evidence_for(learner.id)
    assert [e.skill_id for e in evidence] == [py]
    assert get_container().registry.resolve("pythonic coding", 1.0).skill_id == py


def test_career_role_lifecycle(client, account):
    reviewer, chooser, newcomer = account("Review R", "reviewer"), account("Chooser C"), account("New N")
    h = reviewer.headers
    py = skills(client, h, "Python")["Python"]["skill_id"]
    body = {"title": "Automation Engineer", "description": "Scripts things", "requirements": [{"skill_id": py, "target_level": 3, "importance": 1, "critical": True}]}
    assert client.post(f"{A}/career-roles", json={**body, "requirements": []}, headers=h).status_code == 422
    assert client.post(f"{A}/career-roles", json={**body, "requirements": body["requirements"] * 2}, headers=h).status_code == 422
    made = client.post(f"{A}/career-roles", json=body, headers=h)
    assert made.status_code == 201 and made.json()["slug"] == "automation-engineer" and made.json()["learners"] == 0
    assert client.post(f"{A}/career-roles", json=body, headers=h).status_code == 409
    assert "automation-engineer" in {r["slug"] for r in client.get("/api/v1/careers", headers=chooser.headers).json()}
    client.post("/api/v1/goals", json={"role_slug": "automation-engineer", "hours_per_week": 4}, headers=chooser.headers)
    changed = client.patch(f"{A}/career-roles/automation-engineer", json={"requirements": [{"skill_id": py, "target_level": 4, "importance": 0.5, "critical": False}]}, headers=h)
    assert changed.json()["requirements"][0]["target_level"] == 4 and changed.json()["learners"] == 1
    assert client.delete(f"{A}/career-roles/automation-engineer", headers=h).json() == {"result": "archived"}
    assert "automation-engineer" in {r["slug"] for r in client.get("/api/v1/careers", headers=chooser.headers).json()}
    assert client.get("/api/v1/careers/automation-engineer/readiness", headers=chooser.headers).status_code == 200
    assert "automation-engineer" not in {r["slug"] for r in client.get("/api/v1/careers", headers=newcomer.headers).json()}
    assert client.post("/api/v1/goals", json={"role_slug": "automation-engineer", "hours_per_week": 4}, headers=newcomer.headers).status_code == 404
    spare = client.post(f"{A}/career-roles", json={**body, "title": "Spare Role"}, headers=h).json()["slug"]
    assert client.delete(f"{A}/career-roles/{spare}", headers=h).json() == {"result": "deleted"}


def test_question_moderation(client, account):
    reviewer, learner = account("Review R", "reviewer"), account("Learner L")
    h = reviewer.headers
    py = skills(client, h, "Python")["Python"]["skill_id"]
    a = client.post("/api/v1/assessments", json={"skill": py, "n_questions": 5}, headers=learner.headers).json()
    plain = lambda i: not client.get(f"{A}/questions/{i}", headers=h).json()["code_snippet"]  # noqa: E731
    shown = next(q for q in a["questions"] if plain(q["question_id"]))
    client.post(f"/api/v1/assessments/{a['assessment_id']}/submit", json={"answers": {q["question_id"]: 0 for q in a["questions"]}}, headers=learner.headers)
    qid = shown["question_id"]
    before = client.get(f"{A}/questions/{qid}", headers=h).json()
    assert before["answered"] == 1 and before["correct_rate"] in (0, 1) and before["flag"] is None
    bad = client.patch(f"{A}/questions/{qid}", json={"options": ["only", "two"]}, headers=h)
    assert bad.status_code == 422 and bad.json()["error"]["details"]["problems"]
    other = client.get(f"{A}/questions", params={"skill_id": py, "limit": 200}, headers=h).json()["items"]
    twin = next(x for x in other if x["id"] != qid and plain(x["id"]))
    assert client.patch(f"{A}/questions/{qid}", json={"question_text": twin["question_text"]}, headers=h).status_code == 409
    edited = client.patch(f"{A}/questions/{qid}", json={"question_text": "After editing, which option is the correct one for this?"}, headers=h).json()
    assert edited["version"] == before["version"] + 1 and edited["status"] == "validated"      # no approval step
    result = client.get(f"/api/v1/assessments/{a['assessment_id']}/results", headers=learner.headers)
    assert "After editing" not in result.text                                                   # past attempts keep their copy

    assert client.patch(f"{A}/questions/{qid}", json={"status": "deprecated"}, headers=h).json()["status"] == "deprecated"
    assert qid not in {r["id"] for r in get_container().assessments.candidates(py)}
    assert client.patch(f"{A}/questions/{qid}", json={"status": "validated"}, headers=h).json()["status"] == "validated"
    assert qid in {r["id"] for r in get_container().assessments.candidates(py)}
    bulk = client.post(f"{A}/questions/bulk-status", json={"ids": [qid, twin["id"], "missing"], "status": "deprecated"}, headers=h).json()
    assert bulk["updated"] == 2 and [f["id"] for f in bulk["failed"]] == ["missing"]
    assert client.get(f"{A}/questions", params={"status": "deprecated"}, headers=h).json()["total"] == 2
    assert client.get(f"{A}/questions?flagged=true", headers=h).json()["total"] == 0
    # ten wrong answers raise a flag
    db = get_container().store.db
    with db.begin() as c:
        for i in range(10):
            c.execute(sa.insert(T.assessment_attempts).values(attempt_id=f"f{i}", learner_id=learner.id, skill_id=py, question_ids="[]", status="open", results="[]", started_at="2026-01-01T00:00:00+00:00"))
            c.execute(sa.insert(T.assessment_attempt_questions).values(id=f"aq{i}", attempt_id=f"f{i}", question_id=twin["id"], question_snapshot={}, displayed_order=0, is_correct=False))
    flagged = client.get(f"{A}/questions?flagged=true", headers=h).json()["items"]
    assert [(x["id"], x["flag"]) for x in flagged] == [(twin["id"], "rarely_correct")]
