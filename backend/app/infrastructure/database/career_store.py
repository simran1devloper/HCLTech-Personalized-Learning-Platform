"""Career roles in the database (revision 0012). The list in ``domains/careers/service.py`` only seeds it."""
from __future__ import annotations

from sqlalchemy import delete, insert, select

from app.domains.careers.models import CareerRole, SkillRequirement
from app.infrastructure.database import tables as T
from app.infrastructure.database.engine import Db

R, Q = T.career_roles, T.career_role_requirements


class CareerStore:
    def __init__(self, db: Db):
        self.db = db

    def load_all(self) -> list[CareerRole]:
        """Every role, archived ones included, in two queries."""
        s = T.skills
        with self.db.begin() as c:
            roles = c.execute(select(R).order_by(R.c.slug)).all()
            reqs = c.execute(select(Q, s.c.slug.label("skill_slug")).select_from(Q.join(s, s.c.skill_id == Q.c.skill_id))
                             .order_by(Q.c.role_slug, Q.c.position)).all()
        by_role: dict[str, list[SkillRequirement]] = {}
        for x in reqs:
            by_role.setdefault(x.role_slug, []).append(SkillRequirement(skill_slug=x.skill_slug, target_level=x.target_level, importance=x.importance, critical=x.critical))
        return [CareerRole(role_id=r.slug, slug=r.slug, title=r.title, description=r.description, market_notes=r.market_notes, status=r.status,
                           requirements=by_role.get(r.slug, [])) for r in roles]

    def seed(self, roles: list[CareerRole], registry) -> int:
        """Copy built-in roles that are neither stored nor deliberately deleted. Stored roles are never changed. Returns how many were added."""
        d = T.catalogue_deletions
        with self.db.begin() as c:
            known = set(c.execute(select(R.c.slug)).scalars()) | set(c.execute(select(d.c.item_key).where(d.c.kind == "role")).scalars())
        missing = [r for r in roles if r.slug not in known]
        if not missing:
            return 0
        ids = {s.slug: s.skill_id for s in registry.repo.list(limit=100000)[0]}
        now = T.utcnow()
        with self.db.begin() as c:
            for role in missing:
                c.execute(insert(R).values(slug=role.slug, title=role.title, description=role.description, market_notes=role.market_notes, status="active",
                                           managed_by="seed", created_at=now, updated_at=now))
                rows = []
                for q in role.requirements:
                    skill = registry.resolve(q.skill_slug, 1.0) if q.skill_slug not in ids else None
                    sid = ids.get(q.skill_slug) or (skill.skill_id if skill else None)
                    if sid and sid not in {x["skill_id"] for x in rows}:   # a deleted skill is left out rather than invented
                        rows.append({"role_slug": role.slug, "skill_id": sid, "position": len(rows), "target_level": q.target_level,
                                     "importance": q.importance, "critical": q.critical})
                if rows:
                    c.execute(insert(Q), rows)
        return len(missing)

    @staticmethod
    def replace_requirements(c, slug: str, rows: list[dict]) -> None:
        c.execute(delete(Q).where(Q.c.role_slug == slug))
        c.execute(insert(Q), [{"role_slug": slug, "position": i, **r} for i, r in enumerate(rows)])
