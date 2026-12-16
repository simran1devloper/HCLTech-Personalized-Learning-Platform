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
    assert put(client, checked=[9]).status_code == 422
    assert put(client, link="javascript:alert(1)").status_code == 422
    done = put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", done=True).json()
    assert done["status"] == "done" and done["completed_at"]
    assert put(client, checked=[0, 1, 2, 3], link="https://example.com/repo", done=True).json()["completed_at"] == done["completed_at"]
    listed = {x["skill_name"]: x["status"] for x in client.get(API, headers=H()).json()["items"]}
    assert listed["SQL"] == "done" and listed["Python"] == "not_started" and len(listed) == len(TASKS)
    assert client.get(f"{API}/{sid_of(client)}", headers=H("learner-2")).json()["status"] == "not_started"   # private to the learner


def test_done_is_a_claim_not_evidence(client, model):  # noqa: F811
    put(client, checked=[0, 1, 2, 3], note="I built it", done=True)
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
