"""The courses in use: the built-in defaults, overlaid with what staff saved."""
from __future__ import annotations

import time

from sqlalchemy import delete, insert, select

from app.domains.curriculum.data import CURRICULA, Curriculum, Module
from app.infrastructure.database import tables as T

t = T.skill_courses


class CourseCatalogue:
    CACHE_TTL_S = 15.0      # how long another process may keep serving a course that staff just changed

    def __init__(self, db):
        self.db = db
        self.invalidate()

    def invalidate(self) -> None:
        self._loaded_at, self._courses, self._topics, self._edited = float("-inf"), {}, {}, set()

    def all(self) -> dict[str, Curriculum]:
        if time.monotonic() - self._loaded_at >= self.CACHE_TTL_S:
            with self.db.begin() as c:
                rows = c.execute(select(t)).all()
            courses = dict(CURRICULA)
            for r in rows:
                courses[r.skill_slug] = Curriculum(r.skill_slug, r.skill_name, "1", tuple(
                    Module(m["key"], m["title"], tuple(m["topics"]), tuple(m["concepts"]), tuple(m.get("former_titles", ()))) for m in r.modules))
            self._courses, self._edited = courses, {r.skill_slug for r in rows}
            self._topics = {topic: (cur, m) for cur in courses.values() for m in cur.modules for topic in cur.topics_of(m)}
            self._loaded_at = time.monotonic()
        return self._courses

    def get(self, slug: str) -> Curriculum | None:
        return self.all().get(slug)

    def edited(self) -> set[str]:
        self.all()
        return self._edited

    def for_topic(self, topic: str) -> tuple[Curriculum, Module] | None:
        self.all()
        return self._topics.get(" ".join(topic.split()).lower())

    @staticmethod
    def write(c, slug: str, skill_name: str, modules: list[dict], actor: str) -> None:
        CourseCatalogue.remove(c, slug)
        c.execute(insert(t).values(skill_slug=slug, skill_name=skill_name, modules=modules, updated_at=T.utcnow(), updated_by=actor))

    @staticmethod
    def remove(c, slug: str) -> int:
        return c.execute(delete(t).where(t.c.skill_slug == slug)).rowcount
