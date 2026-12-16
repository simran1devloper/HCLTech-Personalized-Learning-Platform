"""Staff editing of skill courses. A saved course replaces the built-in one; resetting brings the default back."""
from __future__ import annotations

from collections import Counter

from app.core.exceptions import NotFoundError, ValidationFailure
from app.domains.admin import audit
from app.domains.curriculum.catalogue import CourseCatalogue
from app.domains.curriculum.data import CURRICULA, Curriculum
from app.domains.skill_registry.normalize import slugify


class CourseAdmin:
    def __init__(self, c):
        self.c, self.db = c, c.store.db

    def _skill(self, slug: str):
        s = self.c.registry.repo.get_by_slug(slug)
        if not s:
            raise NotFoundError("skill not found")
        return s

    def concepts(self, slug: str) -> dict[str, int]:
        """Question-bank concept areas of the skill, with how many questions each has."""
        return dict(sorted(Counter(q["concept"] for q in self.c.assessments.candidates(self._skill(slug).skill_id)).items()))

    def _view(self, cur: Curriculum) -> dict:
        skill = self.c.registry.repo.get_by_slug(cur.skill_slug)
        counts = Counter(q["concept"] for q in self.c.assessments.candidates(skill.skill_id)) if skill else Counter()
        return {"skill_slug": cur.skill_slug, "skill_name": cur.skill_name, "customised": cur.skill_slug in self.c.courses.edited(),
                "has_default": cur.skill_slug in CURRICULA,
                "modules": [{"key": m.key, "title": m.title, "topics": list(m.topics), "concepts": list(m.concepts),
                             "questions": sum(counts[k] for k in m.concepts)} for m in cur.modules]}

    def courses(self) -> list[dict]:
        return [self._view(x) for x in sorted(self.c.courses.all().values(), key=lambda x: x.skill_name.lower())]

    def save(self, actor: str, slug: str, modules: list[dict]) -> dict:
        current = self.c.courses.get(slug)
        name = current.skill_name if current else self._skill(slug).name      # fixed once a course exists: it is part of each module's topic
        available = set(self.concepts(slug))
        before = {m.key: m for m in current.modules} if current else {}
        out, keys, titles = [], set(), set()
        for m in modules:
            title = " ".join(m["title"].replace("<", "").replace(">", "").split())
            topics = [t for t in (" ".join(x.replace("<", "").replace(">", "").split()) for x in m["topics"]) if t]
            if len(title) < 2 or not topics:
                raise ValidationFailure("every module needs a title and at least one topic")
            if len(f"{name}: {title}") > 120:
                raise ValidationFailure(f"the title of module '{title}' is too long")
            old = before.get(m.get("key") or "")
            key = old.key if old else slugify(title)
            if not key or key in keys:
                raise ValidationFailure(f"two modules would share the name '{title}'")
            unknown = sorted(set(m["concepts"]) - available)
            if unknown:
                raise ValidationFailure(f"no questions exist for the concept areas: {', '.join(unknown)}")
            former = [t for t in ((old.title, *old.former_titles) if old else ()) if t.lower() != title.lower()]
            names = {t.lower() for t in (title, *former)}
            if names & titles:
                raise ValidationFailure(f"'{title}' is, or used to be, the title of another module")
            keys.add(key)
            titles |= names
            out.append({"key": key, "title": title, "topics": topics, "concepts": list(dict.fromkeys(m["concepts"])), "former_titles": list(dict.fromkeys(former))})
        with self.db.begin() as conn:
            CourseCatalogue.write(conn, slug, name, out, actor)
            audit.record(conn, actor, "course.update" if current else "course.create", "course", slug, {"modules": [x["title"] for x in out]})
        self.c.courses.invalidate()
        return self._view(self.c.courses.get(slug))

    def reset(self, actor: str, slug: str) -> str:
        """Drop the staff version: a built-in course returns to its default, a course staff added is removed."""
        with self.db.begin() as conn:
            if not CourseCatalogue.remove(conn, slug):
                raise NotFoundError("this course has no staff changes")
            audit.record(conn, actor, "course.reset", "course", slug)
        self.c.courses.invalidate()
        return "reset" if slug in CURRICULA else "deleted"
