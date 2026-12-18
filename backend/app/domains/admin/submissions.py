"""Practical projects learners have submitted, for reviewers to read. Read-only: there is no grading or feedback yet."""
from __future__ import annotations

from sqlalchemy import func, select

from app.domains.practical_tasks.catalogue import TASKS
from app.infrastructure.database import tables as T


def submissions(c, *, offset: int, limit: int) -> tuple[list[dict], int]:
    """Newest first. Only submitted work: drafts stay private to the learner."""
    p, u = T.learner_practical_tasks, T.users
    with c.store.db.begin() as conn:
        total = int(conn.execute(select(func.count()).select_from(p).where(p.c.done)).scalar_one())
        rows = conn.execute(select(p, u.c.name, u.c.email).select_from(p.outerjoin(u, u.c.id == p.c.learner_id)).where(p.c.done)
                            .order_by(p.c.completed_at.desc(), p.c.learner_id, p.c.skill_id).offset(offset).limit(limit)).all()
    skills = {s.skill_id: s for s in c.registry.repo.list(limit=100000)[0]}
    out = []
    for r in rows:
        skill = skills.get(r.skill_id)
        task = TASKS.get(skill.slug) if skill else None
        out.append({"user_id": r.learner_id, "name": r.name or "Unknown account", "email": r.email or "", "skill_id": r.skill_id,
                    "skill": skill.name if skill else r.skill_id, "title": task.title if task else "Practical task",
                    "submitted_at": r.completed_at.isoformat() if r.completed_at else None, "link": r.link, "note": r.note,
                    "decisions": r.decisions, "challenges": r.challenges, "learnings": r.learnings})
    return out, total
