"""Database round trips per page request. On a hosted database each costs hundreds of milliseconds, so a query inside a loop turns a page
into minutes of waiting (the dashboard once made 484 of them for ten days of history)."""
from datetime import datetime, timedelta, timezone
from sqlalchemy import event
from sqlalchemy.engine import Engine
from app.core.container import get_container
from app.domains.learning_intelligence.proficiency import Evidence, EvidenceKind
from tests.integration.test_skill_explorer_api import H, sid

U = "perf-1"


def test_pages_stay_within_their_query_budget(client):
    client.post("/api/v1/goals", json={"role_slug": "ai-engineer", "hours_per_week": 5}, headers=H(U))
    now = datetime.now(timezone.utc)
    c = get_container()
    for d in range(10):
        c.store.add_evidence(U, [Evidence(skill_id=sid("python"), kind=EvidenceKind.QUIZ, score=0.6, difficulty=3, n_items=5, occurred_at=now - timedelta(days=d), source_id=f"a{d}")])
    # snapshots on 10 different days
    from sqlalchemy import select, update
    from app.infrastructure.database import tables as T
    from app.infrastructure.database.session import get_database
    t = T.proficiency_snapshots
    with get_database().begin() as con:
        for i, r in enumerate(con.execute(select(t.c.snapshot_id).where(t.c.learner_id == U)).all()):
            con.execute(update(t).where(t.c.snapshot_id == r[0]).values(snapshot_at=(now - timedelta(days=i)).isoformat()))
    n = [0]
    def on(*a): n[0] += 1
    event.listen(Engine, "before_cursor_execute", on)
    rid = client.get("/api/v1/roadmaps", headers=H(U)).json()["items"][0]["roadmap_id"]
    calls = {"analytics summary (dashboard)": "/api/v1/analytics/summary", "goals": "/api/v1/goals", "careers": "/api/v1/careers", "roadmap list": "/api/v1/roadmaps",
             "roadmap versions": f"/api/v1/roadmaps/{rid}/versions", "roadmap progress": f"/api/v1/roadmaps/{rid}/progress", "skill graph": "/api/v1/careers/ai-engineer/skill-graph",
             "assessments": "/api/v1/assessments", "proficiency": "/api/v1/proficiency", "skills": "/api/v1/skills?limit=200", "skill gaps": "/api/v1/skill-gaps?role=ai-engineer",
             "readiness": "/api/v1/careers/ai-engineer/readiness", "live roadmap": "/api/v1/careers/cloud-engineer/roadmap"}
    budget = {"analytics summary (dashboard)": 25, "roadmap progress": 14, "skills": 5, "skill gaps": 10, "readiness": 5, "live roadmap": 12}
    try:
        for label, url in calls.items():
            n[0] = 0
            r = client.get(url, headers=H(U))
            assert r.status_code == 200, (url, r.text)
            assert n[0] <= budget.get(label, 5), f"{label} made {n[0]} queries"
        n[0] = 0
        assert client.post("/api/v1/goals", json={"role_slug": "data-engineer", "hours_per_week": 5}, headers=H(U)).status_code == 201
        assert n[0] <= 15, f"saving a goal made {n[0]} queries"
    finally:
        event.remove(Engine, "before_cursor_execute", on)
