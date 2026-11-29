from datetime import datetime, timedelta, timezone

from app.core.container import get_container
from app.domains.admin.performance import PerformanceAdmin
from app.domains.learning_intelligence.proficiency import Evidence, EvidenceKind

NOW = datetime.now(timezone.utc)


def graded(user, skill_id, score, days_ago, *, difficulty=4, items=5, source=None, kind=EvidenceKind.QUIZ):
    get_container().store.add_evidence(user, [Evidence(skill_id=skill_id, kind=kind, score=score, difficulty=difficulty, n_items=items,
                                                       occurred_at=NOW - timedelta(days=days_ago), source_id=source or f"attempt-{user[:8]}-{skill_id[:8]}-{days_ago}")])


def skill(name):
    return get_container().registry.resolve(name, 1.0).skill_id


def ranking(client, admin, **params):
    r = client.get("/api/v1/admin/performance", params=params, headers=admin.headers)
    assert r.status_code == 200, r.text
    return {x["name"]: x for x in r.json()["items"]}


def test_skill_ranking_uses_graded_evidence_minimum_data_and_ties(client, account):
    admin = account("Admin A", "admin")
    strong, close, weak, once, selfmade, off = (account(n) for n in ("Strong S", "Close C", "Weak W", "Once O", "Claims M", "Off D"))
    client.get("/api/v1/skills", headers=admin.headers)
    py = skill("Python")
    for who, score in ((strong, 0.9), (close, 0.86), (weak, 0.4), (off, 1.0)):
        graded(who.id, py, score, 20)
        graded(who.id, py, score, 2)
    graded(once.id, py, 1.0, 1)
    for d in (15, 3):    # self-submitted: a perfect project does not count towards comparison
        graded(selfmade.id, py, 1.0, d, difficulty=5, source=f"manual:repo-{d}", kind=EvidenceKind.PROJECT)
    graded(weak.id, py, 1.0, 1, difficulty=5, source="manual:boast", kind=EvidenceKind.PROJECT)
    client.patch(f"/api/v1/admin/users/{off.id}", json={"status": "disabled"}, headers=admin.headers)

    rows = ranking(client, admin, scope="skill", id=py, tab="proficiency")
    assert "Off D" not in rows
    assert rows["Strong S"]["rank"] == rows["Close C"]["rank"] == 1 and rows["Strong S"]["similar"]      # 0.16 levels apart
    assert rows["Weak W"]["rank"] == 3 and abs(rows["Weak W"]["value"] - 1.6) < 0.01                      # the boast changed nothing
    assert rows["Once O"]["rank"] is None and "needs 2" in rows["Once O"]["why"] and rows["Once O"]["value"] is None
    assert rows["Claims M"]["rank"] is None and rows["Claims M"]["why"] == "no graded assessments"
    assert "Off D" in ranking(client, admin, scope="skill", id=py, tab="proficiency", include_disabled=True)


def test_improvement_needs_two_assessments_a_week_apart(client, account):
    admin, riser, quick, flat = account("Admin A", "admin"), account("Riser R"), account("Quick Q"), account("Flat F")
    client.get("/api/v1/skills", headers=admin.headers)
    sql = skill("SQL")
    graded(riser.id, sql, 0.3, 20), graded(riser.id, sql, 0.9, 1)
    graded(quick.id, sql, 0.3, 3), graded(quick.id, sql, 0.9, 1)
    graded(flat.id, sql, 0.6, 20), graded(flat.id, sql, 0.6, 1)
    rows = ranking(client, admin, scope="skill", id=sql, tab="improvement", days=30)
    assert rows["Riser R"]["rank"] == 1 and rows["Riser R"]["value"] > 0.5 and rows["Riser R"]["from"] < rows["Riser R"]["to"]
    assert rows["Flat F"]["rank"] == 2 and abs(rows["Flat F"]["value"]) < 0.25
    assert rows["Quick Q"]["rank"] is None
    assert ranking(client, admin, scope="skill", id=sql, tab="engagement")["Riser R"]["rank"] is not None


def test_role_readiness_ranks_only_learners_with_that_goal_and_enough_coverage(client, account):
    admin, full, partial, other = account("Admin A", "admin"), account("Full F"), account("Partial P"), account("Other O")
    for who, role in ((full, "python-backend-engineer"), (partial, "python-backend-engineer"), (other, "ai-engineer")):
        client.post("/api/v1/goals", json={"role_slug": role, "hours_per_week": 5}, headers=who.headers)
    c = get_container()
    targets = c.careers.targets_for(c.careers.get_role("python-backend-engineer"))
    for t in targets:
        graded(full.id, t.skill_id, 0.9, 15), graded(full.id, t.skill_id, 0.9, 2)
    graded(partial.id, targets[-1].skill_id, 0.9, 2)
    rows = ranking(client, admin, scope="role", id="python-backend-engineer", tab="readiness")
    assert set(rows) == {"Full F", "Partial P"}
    assert rows["Full F"]["rank"] == 1 and 0 < rows["Full F"]["value"] <= 1
    assert rows["Partial P"]["rank"] is None and "assessed" in rows["Partial P"]["why"]
    # with only graded data, the figure equals what the learner sees
    own = client.get("/api/v1/careers/python-backend-engineer/readiness", headers=full.headers).json()
    assert abs(own["readiness"] - rows["Full F"]["value"]) < 0.002


def test_side_by_side_comparison_and_individual_view_match_the_learner(client, account):
    admin, a, b = account("Admin A", "admin"), account("Asha A"), account("Bala B")
    client.get("/api/v1/skills", headers=admin.headers)
    py, sql = skill("Python"), skill("SQL")
    for who, p, q in ((a, 0.9, 0.5), (b, 0.6, 0.52)):
        for d in (14, 1):
            graded(who.id, py, p, d), graded(who.id, sql, q, d)
    out = client.get("/api/v1/admin/performance/compare", params={"users": [a.id, b.id]}, headers=admin.headers).json()
    assert {s["skill"] for s in out["skills"]} == {"Python", "SQL"}
    assert "Asha A is 1.2 levels ahead of Bala B in Python." in out["findings"]
    assert any("similar in SQL" in f for f in out["findings"]) and out["findings"][0] == "Asha A leads in 1 skill."
    assert client.get("/api/v1/admin/performance/compare", params={"users": [a.id, a.id]}, headers=admin.headers).status_code == 422

    mine = client.get("/api/v1/analytics/summary", headers=a.headers).json()
    seen = client.get(f"/api/v1/admin/users/{a.id}/performance", headers=admin.headers).json()
    for key in ("skills_assessed", "strongest", "weakest", "assessments_completed", "career"):
        assert seen["summary"][key] == mine[key], key
    assert "password" not in str(seen)
    actions = [r["action"] for r in client.get("/api/v1/admin/audit?action=performance", headers=admin.headers).json()["items"]]
    assert actions.count("performance.compare") == 2 and "performance.view" in actions


def test_ties_are_measured_from_the_leader_so_they_cannot_chain():
    rows = [{"name": n, "value": v, "why": None} for n, v in (("a", 3.0), ("b", 2.8), ("c", 2.6), ("d", 2.4))]
    ranked = {r["name"]: r["rank"] for r in PerformanceAdmin._rank(rows, 0.25)}
    assert ranked == {"a": 1, "b": 1, "c": 3, "d": 3}


def test_bad_requests(client, account):
    admin = account("Admin A", "admin")
    for params, code in (({"scope": "role", "id": "nope", "tab": "readiness"}, 404), ({"scope": "skill", "id": "nope", "tab": "proficiency"}, 404),
                         ({"scope": "skill", "id": "x", "tab": "readiness"}, 422)):
        assert client.get("/api/v1/admin/performance", params=params, headers=admin.headers).status_code == code, params
