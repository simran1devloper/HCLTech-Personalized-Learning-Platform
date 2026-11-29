"""Who did what, to which record, and when. Written inside the transaction that makes the change. Never store secrets or email addresses."""
from __future__ import annotations

from sqlalchemy import Connection, func, insert, select

from app.infrastructure.database import tables as T
from app.infrastructure.database.engine import Db


def record(c: Connection, actor: str | None, action: str, entity: str, entity_id: str | None = None, details: dict | None = None) -> None:
    c.execute(insert(T.audit_log).values(user_id=actor, action=action, entity=entity, entity_id=entity_id, details=details or {}, created_at=T.utcnow()))


def entries(db: Db, *, actor: str | None = None, action: str | None = None, offset: int = 0, limit: int = 50) -> tuple[list[dict], int]:
    a, u = T.audit_log, T.users
    where = []
    if actor:
        where.append(a.c.user_id == actor)
    if action:
        where.append(a.c.action.like(action.replace("%", "").replace("_", "") + "%"))
    with db.begin() as c:
        total = c.execute(select(func.count()).select_from(a).where(*where)).scalar_one()
        rows = c.execute(select(a, u.c.name.label("actor_name")).select_from(a.outerjoin(u, u.c.id == a.c.user_id)).where(*where)
                         .order_by(a.c.audit_id.desc()).offset(offset).limit(limit)).all()
    return [{"id": r.audit_id, "actor_id": r.user_id, "actor_name": r.actor_name, "action": r.action, "entity": r.entity,
             "entity_id": r.entity_id, "details": r.details or {}, "created_at": r.created_at.isoformat()} for r in rows], int(total)
