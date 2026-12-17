"""Dashboard counts of learners per role: one vote per learner (latest goal), focus roles listed even when empty."""
from __future__ import annotations

from app.core.config import get_settings
from tests.conftest import make_token

H = lambda u: {"Authorization": f"Bearer {make_token(u)}"}  # noqa: E731
URL = "/api/v1/community/roles"


def goal(client, user, role):
    assert client.post("/api/v1/goals", json={"role_slug": role, "hours_per_week": 5}, headers=H(user)).status_code == 201


def test_learners_are_counted_once_under_their_latest_goal(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "COMMUNITY_SAMPLE_DATA", False)
    assert client.get(URL, headers=H("a")).json()["total_learners"] == 0
    goal(client, "a", "network-lan-engineer"); goal(client, "a", "java-full-stack-developer")     # changed their mind
    goal(client, "b", "java-full-stack-developer"); goal(client, "c", "ai-engineer")
    d = client.get(URL, headers=H("a")).json()
    by = {r["slug"]: r["learners"] for r in d["focus"]}
    assert d["total_learners"] == 3 and d["other_learners"] == 1 and len(by) == 6
    assert by["java-full-stack-developer"] == 2 and by["network-lan-engineer"] == 0 and d["focus"][0]["slug"] == "java-full-stack-developer"
    assert "learner" not in str(d["focus"]).replace("learners", "")      # counts only, no identities


def test_the_counts_need_a_signed_in_user(client):
    assert client.get(URL).status_code == 401


def test_sample_numbers_are_flagged_as_sample(client):
    d = client.get(URL, headers=H("a")).json()
    assert d["sample"] is True and d["total_learners"] == sum(r["learners"] for r in d["focus"]) + d["other_learners"] > 0
