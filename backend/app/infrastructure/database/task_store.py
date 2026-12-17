"""A learner's progress on practical tasks (one row per learner and skill)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from app.infrastructure.database import tables as T
from app.infrastructure.database.engine import Db
from app.infrastructure.database.session import insert_for

P = T.learner_practical_tasks


class TaskStore:
    def __init__(self, db: Db):
        self.db = db

    def all(self, user_id: str) -> dict[str, dict]:
        with self.db.begin() as c:
            return {r.skill_id: dict(r._mapping) for r in c.execute(select(P).where(P.c.learner_id == user_id))}

    def get(self, user_id: str, skill_id: str) -> dict | None:
        with self.db.begin() as c:
            r = c.execute(select(P).where(P.c.learner_id == user_id, P.c.skill_id == skill_id)).first()
        return dict(r._mapping) if r else None

    def save(self, user_id: str, skill_id: str, *, checked: list[int], link: str, note: str, done: bool,
             decisions: str = "", challenges: str = "", learnings: str = "") -> None:
        now = datetime.now(timezone.utc)
        previous = self.get(user_id, skill_id)
        completed = ((previous or {}).get("completed_at") or now) if done else None
        values = {"checked": checked, "link": link, "note": note, "done": done, "decisions": decisions, "challenges": challenges, "learnings": learnings, "completed_at": completed, "updated_at": now}
        with self.db.begin() as c:
            c.execute(insert_for(self.db, P).values(learner_id=user_id, skill_id=skill_id, **values)
                      .on_conflict_do_update(index_elements=[P.c.learner_id, P.c.skill_id], set_=values))
