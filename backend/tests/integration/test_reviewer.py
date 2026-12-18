"""Reviewers read submitted projects and performance; drafts stay private and people management stays with admins."""
from __future__ import annotations

from app.core.container import get_container
from app.domains.admin import audit

A = "/api/v1/admin"
T = "/api/v1/practical-tasks"


def test_a_reviewer_sees_submitted_work_and_performance_but_not_drafts_or_people(client, account):
    reviewer, learner = account("Review R", "reviewer"), account("Learner L")
    sql = next(x["skill_id"] for x in client.get(T, headers=learner.headers).json()["items"] if x["skill_name"] == "SQL")
    body = {"checked": [0, 1, 2, 3], "link": "https://example.com/r", "note": "n", "decisions": "d"}
    client.put(f"{T}/{sql}", json=body, headers=learner.headers)
    assert client.get(f"{A}/submissions", headers=reviewer.headers).json()["total"] == 0          # a draft is not a submission
    assert client.put(f"{T}/{sql}", json={**body, "done": True}, headers=learner.headers).status_code == 200
    d = client.get(f"{A}/submissions", headers=reviewer.headers).json()
    item = d["items"][0]
    assert d["total"] == 1 and item["email"] == learner.email and item["skill"] == "SQL" and item["decisions"] == "d" and item["submitted_at"]
    assert client.get(f"{A}/users/{learner.id}/performance", headers=reviewer.headers).status_code == 200
    assert client.get(f"{A}/users", headers=reviewer.headers).status_code == 403
    assert client.get(f"{A}/submissions", headers=learner.headers).status_code == 403
    seen, _ = audit.entries(get_container().store.db, actor=reviewer.id, action="submissions.view", offset=0, limit=10)
    assert seen                                                                                    # looking is recorded
