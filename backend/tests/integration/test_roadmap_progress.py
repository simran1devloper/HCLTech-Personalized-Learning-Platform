"""The roadmap follows the career goal, and its checklist comes only from stored records."""
from datetime import datetime, timezone

from app.core.container import get_container
from app.domains.learning_intelligence.proficiency import Evidence, EvidenceKind
from tests.integration.test_skill_explorer_api import H, sid

USER = "planner-1"


def set_goal(client, role, hours=5, user=USER):
    r = client.post("/api/v1/goals", json={"role_slug": role, "hours_per_week": hours}, headers=H(user))
    assert r.status_code == 201, r.text


def progress(client, user=USER):
    r = client.get("/api/v1/roadmaps/active/progress", headers=H(user))
    assert r.status_code == 200, r.text
    return r.json()


def take_quiz(client, skill, correct: bool, user=USER):
    a = client.post("/api/v1/assessments", json={"skill": skill, "n_questions": 5}, headers=H(user)).json()
    rows = get_container().assessments.attempt_questions(a["assessment_id"])
    answers = {}
    for r in rows:
        q = r["question_snapshot"]
        right = q["correct"]
        answers[q["question_id"]] = right if correct else [i for i in range(len(q["options"])) if i not in right][:1]
    res = client.post(f"/api/v1/assessments/{a['assessment_id']}/submit", json={"answers": answers}, headers=H(user))
    assert res.status_code == 200, res.text
    return res.json()


def item(p, name):
    return next(m for m in p["milestones"] if m["skill_name"] == name)


def graded_mastery(skill_slug, user=USER):
    now = datetime.now(timezone.utc)
    get_container().store.add_evidence(user, [Evidence(skill_id=sid(skill_slug), kind=EvidenceKind.QUIZ, score=0.95, difficulty=4.5, n_items=10, occurred_at=now, source_id=f"t{i}")
                                              for i in range(3)])


def test_saving_a_goal_creates_its_roadmap_and_switching_changes_the_active_one(client):
    set_goal(client, "ai-engineer")
    first = progress(client)
    assert first["goal"] == "ai-engineer" and first["goal_title"] == "AI Engineer" and first["summary"]["total"] > 0
    set_goal(client, "devops-engineer")
    second = progress(client)
    assert second["goal"] == "devops-engineer" and second["roadmap_id"] != first["roadmap_id"]
    set_goal(client, "ai-engineer")
    assert progress(client)["roadmap_id"] == first["roadmap_id"]               # earlier plan kept, not duplicated
    assert len(client.get("/api/v1/roadmaps", headers=H(USER)).json()["items"]) == 2


def test_new_learner_has_nothing_ticked_and_dependants_are_locked_with_a_reason(client):
    set_goal(client, "ai-engineer")
    p = progress(client)
    assert p["summary"]["completed"] == 0 and p["summary"]["percent"] == 0
    assert all(m["content"] is None and m["quiz"]["attempts"] == 0 for m in p["milestones"])
    locked = [m for m in p["milestones"] if m["status"] == "locked"]
    assert locked and all(m["locked_by"] for m in locked)
    assert item(p, "Python")["status"] == "up_next" and p["next_item_id"]
    s = p["summary"]
    assert s["completed"] + s["in_progress"] + s["up_next"] + s["locked"] == s["total"]


def test_failed_quiz_stays_unticked_and_a_pass_ticks_it_with_the_score(client):
    set_goal(client, "ai-engineer")
    take_quiz(client, "Python", correct=False)
    q = item(progress(client), "Python")["quiz"]
    assert q["attempts"] == 1 and not q["passed"] and q["best_score"] < q["pass_score"]
    take_quiz(client, "Python", correct=True)
    m = item(progress(client), "Python")
    assert m["quiz"]["passed"] and m["quiz"]["attempts"] == 2 and m["quiz"]["best_score"] == 1.0
    assert len(m["quiz"]["history"]) == 2 and m["status"] == "in_progress" and 0 < m["progress"] < 100


def test_study_guide_sections_tick_the_content_item(client):
    set_goal(client, "ai-engineer")
    c = get_container()
    s = c.history.create_session(USER, "Python", "beginner", [("overview", "Overview"), ("deep_dive", "Deep dive")])
    for key, expect_done in (("overview", False), ("deep_dive", True)):
        c.history.set_state(USER, s["id"], key, understood=True)
        content = item(progress(client), "Python")["content"]
        assert content["completed"] is expect_done and content["total_sections"] == 2


def test_graded_mastery_completes_the_milestone_unlocks_the_next_and_adds_a_version(client):
    set_goal(client, "ai-engineer")
    before = progress(client)
    waiting = {m["skill_name"] for m in before["milestones"] if any(b["name"] == "Python" for b in m["locked_by"])}
    graded_mastery("python")
    take_quiz(client, "SQL", correct=True)                                   # any counted quiz re-plans
    after = progress(client)
    assert item(after, "Python")["status"] == "completed" and item(after, "Python")["progress"] == 100
    assert after["version"] == before["version"] + 1 and any("Python" in c for c in after["change_summary"])
    assert after["summary"]["percent"] > before["summary"]["percent"] and after["summary"]["completed_hours"] > 0
    still = {m["skill_name"] for m in after["milestones"] if any(b["name"] == "Python" for b in m["locked_by"])}
    assert waiting and not still


def test_nothing_new_means_no_new_version_and_changed_hours_means_one(client):
    set_goal(client, "ai-engineer", hours=5)
    set_goal(client, "ai-engineer", hours=5)
    assert progress(client)["version"] == 1
    set_goal(client, "ai-engineer", hours=10)
    p = progress(client)
    assert p["version"] == 2 and p["hours_per_week"] == 10


def test_a_level_already_reached_is_not_locked_behind_prerequisites(client):
    set_goal(client, "ai-engineer")
    assert item(progress(client), "FastAPI")["status"] == "locked"
    get_container().store.add_evidence(USER, [Evidence(skill_id=sid("fastapi"), kind=EvidenceKind.QUIZ, score=0.95, difficulty=4.5, n_items=10,
                                                       occurred_at=datetime.now(timezone.utc), source_id="one")])
    m = item(progress(client), "FastAPI")
    assert m["level_reached"] and m["status"] == "in_progress" and not m["locked_by"]


def test_proven_skills_outside_a_new_career_are_kept_as_achievements(client):
    set_goal(client, "ai-engineer")
    graded_mastery("rag")
    set_goal(client, "devops-engineer")
    p = progress(client)
    assert "RAG" not in {m["skill_name"] for m in p["milestones"]}
    assert "RAG" in {a["name"] for a in p["achievements"]}


def test_progress_is_private(client):
    set_goal(client, "ai-engineer")
    rid = progress(client)["roadmap_id"]
    assert client.get(f"/api/v1/roadmaps/{rid}/progress", headers=H("someone-else")).status_code == 404
    assert client.get("/api/v1/roadmaps/active/progress", headers=H("someone-else")).status_code == 404
    assert client.get("/api/v1/roadmaps/active/progress").status_code == 401


def test_generate_and_replan_follow_the_same_rules_and_never_duplicate(client):
    set_goal(client, "ai-engineer")
    rid = progress(client)["roadmap_id"]
    again = client.post("/api/v1/roadmaps/generate", json={"role_slug": "ai-engineer", "hours_per_week": 5}, headers=H(USER)).json()
    assert again["roadmap_id"] == rid and len(client.get("/api/v1/roadmaps", headers=H(USER)).json()["items"]) == 1
    # one strong quiz reaches the level but is not enough evidence to drop the skill
    get_container().store.add_evidence(USER, [Evidence(skill_id=sid("python"), kind=EvidenceKind.QUIZ, score=0.95, difficulty=4.5, n_items=10,
                                                       occurred_at=datetime.now(timezone.utc), source_id="one")])
    client.post(f"/api/v1/roadmaps/{rid}/replan", headers=H(USER))
    m = item(progress(client), "Python")
    assert m["status"] == "in_progress" and "1 more quiz" in m["remaining"]


def test_targets_match_the_skill_checklist(client):
    set_goal(client, "ai-engineer")
    graph = client.get("/api/v1/careers/ai-engineer/skill-graph", headers=H(USER)).json()
    targets = {n["name"]: round(n["target"], 2) for n in graph["nodes"]}
    assert all(m["target_level"] == targets[m["skill_name"]] for m in progress(client)["milestones"])


def test_next_step_prefers_the_skill_already_started(client):
    set_goal(client, "ai-engineer")
    open_now = [m for m in progress(client)["milestones"] if m["status"] == "up_next"]
    later = open_now[-1]
    get_container().store.add_evidence(USER, [Evidence(skill_id=later["skill_id"], kind=EvidenceKind.QUIZ, score=0.3, difficulty=2, n_items=5,
                                                       occurred_at=datetime.now(timezone.utc), source_id="started")])
    p = progress(client)
    assert len(open_now) > 1 and p["next_item_id"] == later["item_id"]


def test_dashboard_completion_counts_only_the_current_goal(client):
    set_goal(client, "ai-engineer")
    set_goal(client, "devops-engineer")
    total = progress(client)["summary"]["total"]
    c = client.get("/api/v1/analytics/summary", headers=H(USER)).json()["roadmap_completion"]
    assert c["total"] == total and [r["goal"] for r in c["roadmaps"]] == ["devops-engineer"]


def live(client, role, user=USER):
    r = client.get(f"/api/v1/careers/{role}/roadmap", headers=H(user))
    assert r.status_code == 200, r.text
    return r.json()


def test_every_career_has_a_live_roadmap_without_saving_anything(client):
    roles = client.get("/api/v1/careers", headers=H(USER)).json()
    assert len(roles) > 1
    for role in roles:
        p = live(client, role["slug"])
        assert p["goal"] == role["slug"] and p["milestones"] and p["skills"] and p["roadmap_id"] is None and not p["is_goal"]
        assert all(m["why"] and m["objectives"] for m in p["milestones"])
    assert client.get("/api/v1/roadmaps", headers=H(USER)).json()["items"] == []
    assert client.get("/api/v1/careers/nope/roadmap", headers=H(USER)).status_code == 404


def test_live_roadmap_of_the_goal_matches_the_stored_one(client):
    set_goal(client, "ai-engineer", hours=8)
    p, stored = live(client, "ai-engineer"), progress(client)
    assert p["is_goal"] and not p["stale"] and p["roadmap_id"] == stored["roadmap_id"] and p["hours_per_week"] == 8
    assert [m["item_id"] for m in p["milestones"]] == [m["item_id"] for m in stored["milestones"]]
    browsed = live(client, "devops-engineer")
    assert not browsed["is_goal"] and progress(client)["goal"] == "ai-engineer"


def test_live_roadmap_shows_new_evidence_at_once_and_flags_the_stored_plan_as_behind(client):
    set_goal(client, "ai-engineer")
    graded_mastery("python")                                    # nothing has re-planned yet
    p = live(client, "ai-engineer")
    assert item(p, "Python")["status"] == "completed" and p["stale"]
    assert client.get("/api/v1/roadmaps", headers=H(USER)).json()["items"][0]["version"] == 1      # reading wrote nothing


def test_live_roadmap_follows_staff_changes_to_a_career(client):
    set_goal(client, "ai-engineer")
    c = get_container()
    role = c.careers.get_role("ai-engineer")
    gone = "rag"
    trimmed = role.model_copy(update={"requirements": [r for r in role.requirements if r.skill_slug != gone]})
    c.careers._roles, c.careers._loader = {**c.careers._all(), role.slug: trimmed}, None
    c.explorer.invalidate()
    assert "RAG" not in {m["skill_name"] for m in live(client, "ai-engineer")["milestones"]}
