"""User management: search, disable, access roles, sign-out everywhere and permanent deletion."""
from __future__ import annotations

from sqlalchemy import Connection, delete, func, insert, or_, select, update

from app.core import access
from app.core.exceptions import ConflictError, NotFoundError, ValidationFailure
from app.domains.admin import audit
from app.infrastructure.database import tables as T
from app.infrastructure.database.engine import Db
from app.infrastructure.database.session import insert_for

ASSIGNABLE_ROLES = ("admin", "reviewer")       # everyone is implicitly a learner

# Permanent deletion. Every column that points at a user must appear in exactly one of these lists (a test enforces it).
# Order matters only where foreign keys do; rows hanging off these (messages, sections, attempt questions, ...) cascade.
OWNED = (
    (T.tutor_feedback, "learner_id"), (T.tutor_tool_executions, "learner_id"), (T.tutor_conversations, "learner_id"),
    (T.assessment_concept_results, "user_id"), (T.assessment_attempts, "learner_id"), (T.skill_evidence, "learner_id"),
    (T.proficiency_snapshots, "learner_id"), (T.learning_paths, "learner_id"), (T.learning_goals, "learner_id"),
    (T.content_session_feedback, "user_id"), (T.content_sessions, "user_id"), (T.learning_history, "user_id"),
    (T.idempotency_keys, "user_id"), (T.user_roles, "user_id"), (T.learner_practical_tasks, "learner_id"),
)
ANONYMISED = ((T.generation_jobs, "requested_by"), (T.courses, "created_by"), (T.user_roles, "granted_by"), (T.audit_log, "user_id"))


def _row(r, roles: set[str]) -> dict:
    return {"id": r.id, "name": r.name, "email": r.email, "status": r.status, "created_at": r.created_at,
            "last_seen_at": r.last_seen_at.isoformat() if r.last_seen_at else None, "roles": sorted(roles | {"learner"})}


def _roles(c: Connection, ids: list[str]) -> dict[str, set[str]]:
    ur = T.user_roles
    out: dict[str, set[str]] = {}
    for uid, role in c.execute(select(ur.c.user_id, ur.c.role).where(ur.c.user_id.in_(ids))):
        out.setdefault(uid, set()).add(role)
    return out


class UserAdmin:
    def __init__(self, db: Db):
        self.db = db

    def search(self, *, q: str | None = None, role: str | None = None, status: str | None = None, offset: int = 0, limit: int = 25) -> tuple[list[dict], int]:
        u, ur = T.users, T.user_roles
        where = []
        if q:
            like = f"%{q.strip().lower().replace('%', '').replace('_', '')}%"
            where.append(or_(func.lower(u.c.name).like(like), func.lower(u.c.email).like(like)))
        if status:
            where.append(u.c.status == status)
        if role in ASSIGNABLE_ROLES:
            where.append(u.c.id.in_(select(ur.c.user_id).where(ur.c.role == role)))
        with self.db.begin() as c:
            total = c.execute(select(func.count()).select_from(u).where(*where)).scalar_one()
            rows = c.execute(select(u).where(*where).order_by(func.lower(u.c.name), u.c.id).offset(offset).limit(limit)).all()
            roles = _roles(c, [r.id for r in rows])
        return [_row(r, roles.get(r.id, set())) for r in rows], int(total)

    def _get(self, c: Connection, user_id: str):
        r = c.execute(select(T.users).where(T.users.c.id == user_id)).first()
        if not r:
            raise NotFoundError("user not found")
        return r

    def detail(self, user_id: str) -> dict:
        a, s, conv, g = T.assessment_attempts, T.content_sessions, T.tutor_conversations, T.learning_goals
        ver, msg, meta = T.content_section_versions, T.tutor_messages, T.tutor_message_metadata
        count = lambda c, t, *w: int(c.execute(select(func.count()).select_from(t).where(*w)).scalar_one())  # noqa: E731
        with self.db.begin() as c:
            r = self._get(c, user_id)
            out = _row(r, _roles(c, [user_id]).get(user_id, set()))
            goals = c.execute(select(g.c.role_slug, g.c.hours_per_week, g.c.created_at).where(g.c.learner_id == user_id).order_by(g.c.created_at.desc())).all()
            study = c.execute(select(func.coalesce(func.sum(ver.c.input_tokens), 0), func.coalesce(func.sum(ver.c.output_tokens), 0))
                              .where(ver.c.session_id.in_(select(s.c.id).where(s.c.user_id == user_id)))).one()
            tutor = c.execute(select(func.coalesce(func.sum(meta.c.input_tokens), 0), func.coalesce(func.sum(meta.c.output_tokens), 0))
                              .select_from(meta.join(msg, msg.c.message_id == meta.c.message_id).join(conv, conv.c.conversation_id == msg.c.conversation_id))
                              .where(conv.c.learner_id == user_id)).one()
            out.update(goals=[{"role_slug": x.role_slug, "hours_per_week": x.hours_per_week, "created_at": x.created_at} for x in goals],
                       counts={"assessments_completed": count(c, a, a.c.learner_id == user_id, a.c.status == "completed"),
                               "study_sessions": count(c, s, s.c.user_id == user_id, s.c.deleted_at.is_(None)),
                               "tutor_conversations": count(c, conv, conv.c.learner_id == user_id)},
                       tokens={"study_content": {"input": int(study[0]), "output": int(study[1])},
                               "tutor": {"input": int(tutor[0]), "output": int(tutor[1])}})
        return out

    # ------------------------------------------------------------------ safety
    def _protect(self, c: Connection, actor: str, user_id: str, verb: str) -> None:
        if actor == user_id:
            raise ConflictError(f"You cannot {verb} your own account.")
        ur, u = T.user_roles, T.users
        # lock the admin rows (PostgreSQL) so two admins cannot remove each other at the same moment
        admins = c.execute(select(ur.c.user_id).select_from(ur.join(u, u.c.id == ur.c.user_id))
                           .where(ur.c.role == "admin", u.c.status == "active").with_for_update()).scalars().all()
        if user_id in admins and len(admins) <= 1:
            raise ConflictError("The last active administrator cannot be removed.")

    def set_status(self, actor: str, user_id: str, status: str) -> dict:
        if status not in ("active", "disabled"):
            raise ValidationFailure("status must be 'active' or 'disabled'")
        with self.db.begin() as c:
            before = self._get(c, user_id).status
            if status == "disabled":
                self._protect(c, actor, user_id, "disable")
            values = {"status": status}
            if status == "disabled":   # also ends existing sign-ins, so enabling again requires a fresh one
                values["token_version"] = T.users.c.token_version + 1
            if before != status:
                c.execute(update(T.users).where(T.users.c.id == user_id).values(**values))
                audit.record(c, actor, f"user.{'disable' if status == 'disabled' else 'enable'}", "user", user_id, {"before": before, "after": status})
        access.invalidate(user_id)
        return self.detail(user_id)

    def grant(self, actor: str, user_id: str, role: str) -> dict:
        if role not in ASSIGNABLE_ROLES:
            raise ValidationFailure(f"role must be one of {', '.join(ASSIGNABLE_ROLES)}")
        with self.db.begin() as c:
            self._get(c, user_id)
            added = c.execute(insert_for(self.db, T.user_roles).values(user_id=user_id, role=role, granted_by=actor, granted_at=T.utcnow())
                              .on_conflict_do_nothing(index_elements=["user_id", "role"]).returning(T.user_roles.c.role)).first()
            if added:
                audit.record(c, actor, "role.grant", "user", user_id, {"role": role})
        return self.detail(user_id)

    def revoke(self, actor: str, user_id: str, role: str) -> dict:
        if role not in ASSIGNABLE_ROLES:
            raise ValidationFailure(f"role must be one of {', '.join(ASSIGNABLE_ROLES)}")
        ur = T.user_roles
        with self.db.begin() as c:
            self._get(c, user_id)
            if role == "admin":
                self._protect(c, actor, user_id, "remove the admin role from")
            if c.execute(delete(ur).where(ur.c.user_id == user_id, ur.c.role == role)).rowcount:
                audit.record(c, actor, "role.revoke", "user", user_id, {"role": role})
        return self.detail(user_id)

    def revoke_sessions(self, actor: str, user_id: str) -> None:
        with self.db.begin() as c:
            self._get(c, user_id)
            c.execute(update(T.users).where(T.users.c.id == user_id).values(token_version=T.users.c.token_version + 1))
            audit.record(c, actor, "user.revoke_sessions", "user", user_id)
        access.invalidate(user_id)

    def delete(self, actor: str, user_id: str, confirm_email: str) -> None:
        """Permanent: removes the account and its learning data in one transaction. Cannot be undone."""
        with self.db.begin() as c:
            r = self._get(c, user_id)
            self._protect(c, actor, user_id, "delete")
            if confirm_email.strip().lower() != r.email.lower():
                raise ValidationFailure("The email address does not match this user.")
            for table, column in OWNED:
                c.execute(delete(table).where(table.c[column] == user_id))
            for table, column in ANONYMISED:
                c.execute(update(table).where(table.c[column] == user_id).values({column: None}))
            log = T.audit_log
            c.execute(update(log).where(log.c.entity == "user", log.c.entity_id == user_id).values(entity_id=None))
            c.execute(delete(T.users).where(T.users.c.id == user_id))
            c.execute(insert(T.catalogue_deletions).values(kind="user", item_key=user_id, deleted_at=T.utcnow()))
            audit.record(c, actor, "user.delete", "user")
        access.invalidate(user_id)
