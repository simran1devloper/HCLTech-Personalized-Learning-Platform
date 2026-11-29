"""Skills and career roles, managed by admins and reviewers.

Anything a person changes here is marked ``managed_by='staff'`` and anything deleted leaves a tombstone, so seeding at the next start
neither rewrites nor recreates it. An item that learners' records point to is never destroyed: it is deprecated or archived instead."""
from __future__ import annotations

import json

from sqlalchemy import delete, func, insert, or_, select, update

from app.core.container import Container
from app.core.exceptions import ConflictError, NotFoundError, ValidationFailure
from app.domains.admin import audit
from app.domains.skill_registry.models import Skill
from app.domains.skill_registry.normalize import slugify
from app.infrastructure.database import tables as T
from app.infrastructure.database.career_store import CareerStore
from app.infrastructure.database.session import insert_for
from app.infrastructure.database.skill_repository import _vals

S, DEP, DEL = T.skills, T.skill_dependencies, T.catalogue_deletions
SKILL_FIELDS = ("name", "description", "category", "difficulty", "estimated_hours", "aliases", "status")
# every table whose rows point at a skill, other than the skill's own prerequisite list
SKILL_REFERENCES = {
    "questions": (T.assessment_question_bank, "skill_id"), "question_jobs": (T.question_generation_jobs, "skill_id"),
    "attempts": (T.assessment_attempts, "skill_id"), "concept_results": (T.assessment_concept_results, "skill_id"),
    "evidence": (T.skill_evidence, "skill_id"), "proficiency_history": (T.proficiency_snapshots, "skill_id"),
    "tutor_conversations": (T.tutor_conversations, "skill_id"), "dependent_skills": (DEP, "prerequisite_id"),
    "child_skills": (S, "parent_skill_id"), "career_roles": (T.career_role_requirements, "skill_id"),
}


class CatalogueAdmin:
    def __init__(self, c: Container):
        self.c, self.db, self.registry = c, c.store.db, c.registry

    def _changed(self) -> None:
        self.c.careers.invalidate()
        self.c.bank.invalidate()

    # ================================================================== skills
    def _skill(self, skill_id: str) -> Skill:
        s = self.registry.repo.get(skill_id)
        if not s:
            raise NotFoundError("skill not found")
        return s

    def usage(self, skill_id: str) -> dict[str, int]:
        with self.db.begin() as c:
            counts = {k: int(c.execute(select(func.count()).select_from(t).where(t.c[col] == skill_id)).scalar_one()) for k, (t, col) in SKILL_REFERENCES.items()}
        return {k: v for k, v in counts.items() if v}

    def skills(self, *, q: str | None = None, status: str | None = None, offset: int = 0, limit: int = 50) -> dict:
        items, total = self.registry.repo.list(q=q, status=status, offset=offset, limit=limit)
        graph, minimum = self.registry.graph(), self.registry.min_levels()
        names = {s.skill_id: s.name for s in self.registry.repo.list(limit=100000)[0]}
        qb = T.assessment_question_bank
        with self.db.begin() as c:
            questions = dict(c.execute(select(qb.c.skill_id, func.count()).where(qb.c.skill_id.in_([s.skill_id for s in items])).group_by(qb.c.skill_id)).all())
        return {"total": total, "offset": offset, "limit": limit, "items": [
            {**s.model_dump(mode="json", exclude={"created_at", "updated_at"}), "questions": questions.get(s.skill_id, 0),
             "prerequisites": [{"skill_id": p, "name": names.get(p, p), "min_proficiency": minimum.get((s.skill_id, p), 2.0)}
                               for p in sorted(graph.direct_prerequisites(s.skill_id), key=lambda x: names.get(x, x))]} for s in items]}

    def _check_names(self, name: str, aliases: list[str], own: str | None) -> None:
        index = self.registry._lookup_index()
        for text in [name, *aliases]:
            key = slugify(text)
            if not key:
                raise ValidationFailure("names and aliases need letters or numbers")
            if index.get(key) not in (None, own):
                raise ConflictError(f"'{text}' is already used by another skill")

    def create_skill(self, actor: str, data: dict) -> dict:
        name = data["name"].strip()
        aliases = [a.strip() for a in dict.fromkeys(data.get("aliases") or []) if a.strip()]
        self._check_names(name, aliases, None)
        skill = Skill(slug=slugify(name), name=name, aliases=aliases, **{k: data[k] for k in ("description", "category", "difficulty", "estimated_hours", "status") if data.get(k) is not None})
        with self.db.begin() as c:
            c.execute(insert(S).values(**_vals(skill), managed_by="staff"))
            c.execute(delete(DEL).where(DEL.c.kind == "skill", DEL.c.item_key == skill.slug))
            audit.record(c, actor, "skill.create", "skill", skill.skill_id, {"name": name})
        self._changed()
        return skill.model_dump(mode="json")

    def update_skill(self, actor: str, skill_id: str, changes: dict) -> dict:
        before = self._skill(skill_id)
        changes = {k: v for k, v in changes.items() if k in SKILL_FIELDS and v is not None}
        if "name" in changes:
            changes["name"] = changes["name"].strip()
        aliases = [a.strip() for a in dict.fromkeys(changes.get("aliases", before.aliases)) if a.strip()]
        name = changes.get("name", before.name)
        if name != before.name and slugify(name) != before.slug and slugify(name) not in {slugify(a) for a in aliases}:
            aliases.append(name)                      # the identifier never changes, so the new name must still be findable
        if "aliases" in changes or name != before.name:
            changes["aliases"] = aliases
            self._check_names(name, aliases, skill_id)
        after = Skill.model_validate({**before.model_dump(), **changes, "updated_at": T.utcnow()})
        old, new = before.model_dump(mode="json"), after.model_dump(mode="json")
        diff = {k: {"before": old[k], "after": new[k]} for k in changes if old[k] != new[k]}
        if diff:
            values = {k: v for k, v in _vals(after).items() if k != "skill_id"}
            with self.db.begin() as c:
                c.execute(update(S).where(S.c.skill_id == skill_id).values(**values, managed_by="staff"))
                audit.record(c, actor, "skill.update", "skill", skill_id, diff)
            self._changed()
        return new

    def delete_skill(self, actor: str, skill_id: str) -> None:
        skill = self._skill(skill_id)
        used = self.usage(skill_id)
        if used:
            raise ConflictError("This skill is in use, so it cannot be deleted. Deprecate it instead to hide it from new work.", details={"usage": used})
        with self.db.begin() as c:
            c.execute(delete(DEP).where(DEP.c.skill_id == skill_id))
            c.execute(delete(S).where(S.c.skill_id == skill_id))
            c.execute(insert_for(self.db, DEL).values(kind="skill", item_key=skill.slug, deleted_at=T.utcnow()).on_conflict_do_nothing())
            audit.record(c, actor, "skill.delete", "skill", skill_id, {"name": skill.name})
        self._changed()

    def merge_skill(self, actor: str, source_id: str, target_id: str) -> dict:
        """Fold a *proposed* skill into an existing one: its names become aliases and its questions and learner records move over."""
        source, target = self._skill(source_id), self._skill(target_id)
        if source_id == target_id:
            raise ValidationFailure("choose a different skill to merge into")
        if source.status.value != "proposed":
            raise ConflictError("only proposed skills can be merged")
        if target.status.value != "active":
            raise ConflictError("merge into an active skill")
        used = self.usage(source_id)
        if blocking := {k: used[k] for k in ("dependent_skills", "child_skills", "career_roles") if k in used}:
            raise ConflictError("remove this skill from prerequisites and career roles first", details={"usage": blocking})
        a, qb, jobs, ev = T.assessment_attempts, T.assessment_question_bank, T.question_generation_jobs, T.skill_evidence
        aliases = list(dict.fromkeys([*target.aliases, source.name, *source.aliases]))
        with self.db.begin() as c:
            if c.execute(select(func.count()).select_from(a).where(a.c.skill_id == source_id, a.c.status == "open")).scalar_one():
                raise ConflictError("a learner has an unfinished assessment on this skill; merge it after they finish")
            if c.execute(select(func.count()).select_from(jobs).where(jobs.c.skill_id == source_id, jobs.c.active == 1)).scalar_one():
                raise ConflictError("questions are being generated for this skill; try again shortly")
            # rows that would duplicate one the target already has are dropped, the rest move
            same = select(qb.c.content_hash).where(qb.c.skill_id == target_id)
            c.execute(delete(qb).where(qb.c.skill_id == source_id, qb.c.content_hash.in_(same)))
            other = ev.alias("other")
            c.execute(delete(ev).where(ev.c.skill_id == source_id, select(other.c.evidence_id).where(
                other.c.skill_id == target_id, other.c.learner_id == ev.c.learner_id, other.c.source_id == ev.c.source_id, other.c.kind == ev.c.kind).exists()))
            for table, column in (SKILL_REFERENCES[k] for k in ("questions", "question_jobs", "attempts", "concept_results", "evidence", "proficiency_history", "tutor_conversations")):
                c.execute(update(table).where(table.c[column] == source_id).values({column: target_id}))
            c.execute(delete(DEP).where(DEP.c.skill_id == source_id))
            c.execute(delete(S).where(S.c.skill_id == source_id))
            c.execute(update(S).where(S.c.skill_id == target_id).values(aliases=json.dumps(aliases), managed_by="staff", updated_at=T.utcnow().isoformat()))
            c.execute(insert_for(self.db, DEL).values(kind="skill", item_key=source.slug, deleted_at=T.utcnow()).on_conflict_do_nothing())
            audit.record(c, actor, "skill.merge", "skill", target_id, {"merged": source.name, "into": target.name})
        self._changed()
        return self._skill(target_id).model_dump(mode="json")

    def set_prerequisite(self, actor: str, skill_id: str, prerequisite_id: str, min_proficiency: float) -> None:
        self._skill(skill_id), self._skill(prerequisite_id)
        self.registry.graph().add_edge(skill_id, prerequisite_id)          # raises CycleError; nothing is saved then
        stmt = insert_for(self.db, DEP).values(skill_id=skill_id, prerequisite_id=prerequisite_id, min_proficiency=min_proficiency)
        stmt = stmt.on_conflict_do_update(index_elements=["skill_id", "prerequisite_id"], set_={"min_proficiency": min_proficiency})
        with self.db.begin() as c:
            c.execute(stmt)
            c.execute(update(S).where(S.c.skill_id == skill_id).values(managed_by="staff"))
            audit.record(c, actor, "skill.prerequisite.set", "skill", skill_id, {"prerequisite": prerequisite_id, "min_proficiency": min_proficiency})
        self._changed()

    def remove_prerequisite(self, actor: str, skill_id: str, prerequisite_id: str) -> None:
        self._skill(skill_id)
        with self.db.begin() as c:
            if not c.execute(delete(DEP).where(DEP.c.skill_id == skill_id, DEP.c.prerequisite_id == prerequisite_id)).rowcount:
                raise NotFoundError("that prerequisite does not exist")
            c.execute(update(S).where(S.c.skill_id == skill_id).values(managed_by="staff"))
            audit.record(c, actor, "skill.prerequisite.remove", "skill", skill_id, {"prerequisite": prerequisite_id})
        self._changed()

    # ================================================================== career roles
    def _learners_by_role(self) -> dict[str, set[str]]:
        """role slug -> learners whose current goal it is, or who have a roadmap for it."""
        g, p = T.learning_goals, T.learning_paths
        with self.db.begin() as c:
            latest = {r.learner_id: r.role_slug for r in c.execute(select(g.c.learner_id, g.c.role_slug).order_by(g.c.created_at))}
            roadmaps = c.execute(select(p.c.learner_id, p.c.body)).all()
        out: dict[str, set[str]] = {}
        for learner, slug in latest.items():
            out.setdefault(slug, set()).add(learner)
        for learner, body in roadmaps:
            out.setdefault(json.loads(body).get("goal", ""), set()).add(learner)
        return out

    def _referenced(self, c, slug: str) -> bool:
        g, p = T.learning_goals, T.learning_paths
        goal = c.execute(select(g.c.goal_id).where(g.c.role_slug == slug).limit(1)).first()
        return bool(goal or c.execute(select(p.c.roadmap_id).where(or_(p.c.body.contains(f'"goal":"{slug}"'), p.c.body.contains(f'"goal": "{slug}"'))).limit(1)).first())

    def roles(self) -> list[dict]:
        self.c.careers.invalidate()
        learners = self._learners_by_role()
        ids = {s.slug: s for s in self.registry.repo.list(limit=100000)[0]}
        return [{"slug": r.slug, "title": r.title, "description": r.description, "status": r.status, "learners": len(learners.get(r.slug, ())),
                 "requirements": [{"skill_id": ids[q.skill_slug].skill_id, "skill": ids[q.skill_slug].name, "target_level": q.target_level,
                                   "importance": q.importance, "critical": q.critical} for q in r.requirements if q.skill_slug in ids]}
                for r in self.c.careers.all_roles()]

    def _role(self, slug: str) -> dict:
        found = next((r for r in self.roles() if r["slug"] == slug), None)
        if not found:
            raise NotFoundError("unknown career role")
        return found

    def _requirements(self, items: list[dict], keep: set[str] = frozenset()) -> list[dict]:
        if not items:
            raise ValidationFailure("a career role needs at least one required skill")
        seen: set[str] = set()
        for q in items:
            skill = self._skill(q["skill_id"])
            if q["skill_id"] in seen:
                raise ValidationFailure(f"{skill.name} is listed twice")
            if skill.status.value == "deprecated" and q["skill_id"] not in keep:
                raise ValidationFailure(f"{skill.name} is deprecated")
            seen.add(q["skill_id"])
        if not any(q["importance"] > 0 for q in items):
            raise ValidationFailure("at least one skill needs an importance above 0")
        return [{k: q[k] for k in ("skill_id", "target_level", "importance", "critical")} for q in items]

    def create_role(self, actor: str, title: str, description: str, requirements: list[dict]) -> dict:
        title = title.strip()
        slug = slugify(title)[:80]
        if not slug:
            raise ValidationFailure("the title needs letters or numbers")
        rows = self._requirements(requirements)
        now, R = T.utcnow(), T.career_roles
        with self.db.begin() as c:
            if c.execute(select(R.c.slug).where(or_(R.c.slug == slug, func.lower(R.c.title) == title.lower()))).first():
                raise ConflictError("a career role with this title already exists")
            if self._referenced(c, slug):      # a deleted role's identifier that records still mention
                raise ConflictError("learner records still refer to this identifier; choose another title")
            c.execute(insert(R).values(slug=slug, title=title, description=description.strip(), market_notes="Curated requirement list; not a labour-market measurement.",
                                       status="active", managed_by="staff", created_at=now, updated_at=now))
            CareerStore.replace_requirements(c, slug, rows)
            c.execute(delete(DEL).where(DEL.c.kind == "role", DEL.c.item_key == slug))
            audit.record(c, actor, "career_role.create", "career_role", slug, {"title": title})
        self._changed()
        return self._role(slug)

    def update_role(self, actor: str, slug: str, *, title: str | None = None, description: str | None = None, status: str | None = None,
                    requirements: list[dict] | None = None) -> dict:
        before, R = self._role(slug), T.career_roles
        values: dict = {}
        if title is not None and title.strip() != before["title"]:
            values["title"] = title.strip()
        if description is not None and description.strip() != before["description"]:
            values["description"] = description.strip()
        if status is not None and status != before["status"]:
            values["status"] = status
        rows = None
        if requirements is not None:
            rows = self._requirements(requirements, keep={q["skill_id"] for q in before["requirements"]})
            if rows == [{k: q[k] for k in ("skill_id", "target_level", "importance", "critical")} for q in before["requirements"]]:
                rows = None
        if values or rows is not None:
            details = {k: {"before": before[k], "after": v} for k, v in values.items()}
            if rows is not None:
                details["requirements"] = {"before": [{k: q[k] for k in ("skill_id", "target_level", "importance", "critical")} for q in before["requirements"]], "after": rows}
            with self.db.begin() as c:
                if "title" in values and c.execute(select(R.c.slug).where(func.lower(R.c.title) == values["title"].lower(), R.c.slug != slug)).first():
                    raise ConflictError("a career role with this title already exists")
                c.execute(update(R).where(R.c.slug == slug).values(**values, managed_by="staff", updated_at=T.utcnow()))
                if rows is not None:
                    CareerStore.replace_requirements(c, slug, rows)
                audit.record(c, actor, "career_role.update", "career_role", slug, details)
            self._changed()
        return self._role(slug)

    def delete_role(self, actor: str, slug: str) -> str:
        """'deleted' when nothing refers to the role; otherwise 'archived', so existing learners keep working."""
        before, R = self._role(slug), T.career_roles
        with self.db.begin() as c:
            if self._referenced(c, slug):
                c.execute(update(R).where(R.c.slug == slug).values(status="archived", managed_by="staff", updated_at=T.utcnow()))
                result = "archived"
            else:
                c.execute(delete(T.career_role_requirements).where(T.career_role_requirements.c.role_slug == slug))
                c.execute(delete(R).where(R.c.slug == slug))
                c.execute(insert_for(self.db, DEL).values(kind="role", item_key=slug, deleted_at=T.utcnow()).on_conflict_do_nothing())
                result = "deleted"
            audit.record(c, actor, f"career_role.{'archive' if result == 'archived' else 'delete'}", "career_role", slug, {"title": before["title"]})
        self._changed()
        return result
