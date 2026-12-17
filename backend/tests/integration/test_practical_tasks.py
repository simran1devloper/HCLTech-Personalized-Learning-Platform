"""Practical tasks: one per seeded skill, progress saved per learner, "done" never counts as proof of skill."""
from __future__ import annotations

from app.core.container import get_container
from app.domains.practical_tasks.catalogue import TASKS
from app.domains.skill_registry.seed import SKILLS
from app.domains.skill_registry.normalize import slugify
from tests.integration.test_study_workspace import CS, H, generate, model  # noqa: F401 - shared fixture

API = "/api/v1/practical-tasks"


def sid_of(client, name="SQL"):
    return next(x["skill_id"] for x in client.get(API, headers=H()).json()["items"] if x["skill_name"] == name)


def put(client, skill=None, user="learner-1", **body):
    return client.put(f"{API}/{skill or sid_of(client)}", json=body, headers=H(user))


def test_every_seeded_skill_has_one_task():
    assert {slugify(row[0]) for row in SKILLS} <= set(TASKS)
    assert all(3 <= len(t.requirements) <= 6 and t.title and t.brief and t.hours > 0 for t in TASKS.values())


def test_progress_is_saved_and_done_needs_every_requirement_and_some_evidence(client, model):  # noqa: F811
    d = client.get(f"{API}/{sid_of(client)}", headers=H()).json()
    assert d["status"] == "not_started" and d["checked"] == [] and len(d["requirements"]) == 4
    assert put(client, checked=[1, 0, 1]).json()["checked"] == [0, 1]
    assert client.get(f"{API}/{sid_of(client)}", headers=H()).json()["status"] == "in_progress"
    assert put(client, checked=[0, 1], note="x", done=True).status_code == 422                 # not every requirement
    assert put(client, checked=[0, 1, 2, 3], done=True).status_code == 422                     # no link or note
    assert put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", done=True).status_code == 422   # SQL also needs a summary and the indexing explanation
    assert put(client, checked=[9]).status_code == 422
    assert put(client, link="javascript:alert(1)").status_code == 422
    done = put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", note="Built the report", decisions="Indexed orders.customer_id", done=True).json()
    assert done["status"] == "done" and done["completed_at"]
    assert put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", note="Built the report", decisions="Indexed orders.customer_id", done=True).json()["completed_at"] == done["completed_at"]
    listed = {x["skill_name"]: x["status"] for x in client.get(API, headers=H()).json()["items"]}
    assert listed["SQL"] == "done" and listed["Python"] == "not_started" and len(listed) == len(TASKS)
    assert client.get(f"{API}/{sid_of(client)}", headers=H("learner-2")).json()["status"] == "not_started"   # private to the learner


def test_done_is_a_claim_not_evidence(client, model):  # noqa: F811
    put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", note="Built the report", decisions="Indexed orders.customer_id", done=True)
    assert client.get("/api/v1/proficiency", headers=H()).json()["items"] == []
    assert get_container().store.snapshots("learner-1") == []


def test_unknown_skill_is_404(client, model):  # noqa: F811
    assert client.get(f"{API}/nothing-here", headers=H()).status_code == 404
    assert put(client, "nothing-here").status_code == 404


def test_a_study_guide_points_at_its_skills_task(client, model):  # noqa: F811
    sid = generate(client, topic="Python")[0][1]["session_id"]
    d = client.get(f"{CS}/{sid}/practical-task", headers=H()).json()
    assert d["skill_id"] == sid_of(client, "Python") and d["status"] == "not_started" and d["title"]
    assert client.get(f"{CS}/{sid}/practical-task", headers=H("learner-2")).status_code == 404
    other = generate(client, topic="Obscure Unbanked Topic")[0][1]["session_id"]
    assert client.get(f"{CS}/{other}/practical-task", headers=H()).json() == {"skill_id": None}


def test_a_written_project_has_milestones_that_adapt_to_the_learner_and_a_separate_submission(client, model):  # noqa: F811
    d = client.get(f"{API}/{sid_of(client)}", headers=H()).json()
    assert d["rich"] and d["difficulty"] == "Intermediate" and d["scenario"] and d["outcome"] and d["level"] == "Beginner"      # unassessed learner
    assert [m["title"] for m in d["milestones"]] == d["requirements"] and len(d["milestones"]) == 4
    first = d["milestones"][0]
    assert first["steps"] and first["hints"] and first["starter"] and first["expected"] and first["acceptance"] and not first["constraints"]
    assert d["submission"] == {"status": "not_submitted", "submitted_at": None}
    assert d["capabilities"] == {"attachments": False, "review": False, "verification": False}
    saved = put(client, checked=[0, 1], decisions="Chose SQLite", challenges="Dates", learnings="LEFT JOIN").json()
    assert [m["done"] for m in saved["milestones"]] == [True, True, False, False] and saved["decisions"] == "Chose SQLite" and saved["submission"]["status"] == "not_submitted"
    assert saved["status"] == "in_progress"
    full = put(client, checked=[0, 1, 2, 3], link="https://example.com/r", note="n", decisions="d", done=True).json()
    assert full["submission"]["status"] == "submitted" and full["submission"]["submitted_at"]
    assert put(client, checked=[0, 1, 2, 3], link="https://example.com/r", note="n", decisions="d").json()["submission"]["status"] == "not_submitted"     # reopened


def test_a_task_without_a_written_project_still_gets_milestones_from_its_requirements(client, model):  # noqa: F811
    d = client.get(f"{API}/{sid_of(client, 'Python')}", headers=H()).json()
    assert not d["rich"] and [m["title"] for m in d["milestones"]] == d["requirements"] and not d["milestones"][0]["steps"]
    assert d["deliverables"][0]["needs"] == "any"
    assert put(client, "nothing", checked=[]).status_code == 404



def test_a_course_shows_its_project_only_after_the_last_module(client, model):  # noqa: F811
    M = "/api/v1/skills/sap-hana/modules"
    first = client.post(f"{M}/fundamentals/session", headers=H()).json()["id"]
    last = client.post(f"{M}/modelling/session", headers=H()).json()["id"]
    assert client.get(f"{CS}/{first}/practical-task", headers=H()).json() == {"skill_id": None}
    d = client.get(f"{CS}/{last}/practical-task", headers=H()).json()
    assert d["skill_name"] == "SAP HANA" and d["title"]
