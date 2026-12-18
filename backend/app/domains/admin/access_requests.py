"""Reviewer access on request: a signed-in user asks, an administrator approves or declines."""
from __future__ import annotations

from sqlalchemy import select

from app.core.exceptions import NotFoundError
from app.domains.admin import audit
from app.domains.admin.users import UserAdmin
from app.infrastructure.database import tables as T
from app.infrastructure.database.roles import RoleRepository
from app.infrastructure.database.session import insert_for

R = T.access_requests
ROLE = "reviewer"


def ask(db, user_id: str) -> str:
    """Records (or renews, after a refusal) a request. Asking twice changes nothing."""
    if RoleRepository(db).roles_of(user_id) & {"admin", ROLE}:
        return "approved"
    with db.begin() as c:
        if not c.execute(select(T.users.c.id).where(T.users.c.id == user_id)).first():
            raise NotFoundError("user not found")
        old = c.execute(select(R.c.status).where(R.c.user_id == user_id)).first()
        if not old or old.status != "pending":
            values = {"status": "pending", "requested_at": T.utcnow(), "decided_at": None, "decided_by": None}
            c.execute(insert_for(db, R).values(user_id=user_id, **values).on_conflict_do_update(index_elements=[R.c.user_id], set_=values))
            audit.record(c, user_id, "access.request", "user", user_id, {"role": ROLE})
    return "pending"


def pending(db) -> list[dict]:
    u = T.users
    with db.begin() as c:
        rows = c.execute(select(R.c.user_id, R.c.requested_at, u.c.name, u.c.email, u.c.created_at)
                         .select_from(R.join(u, u.c.id == R.c.user_id)).where(R.c.status == "pending").order_by(R.c.requested_at)).all()
    return [{"user_id": r.user_id, "name": r.name, "email": r.email, "account_created_at": r.created_at, "requested_at": r.requested_at.isoformat()} for r in rows]


def decide(db, actor: str, user_id: str, approve: bool) -> None:
    with db.begin() as c:
        if not c.execute(select(R.c.user_id).where(R.c.user_id == user_id, R.c.status == "pending")).first():
            raise NotFoundError("there is no pending request for this user")
    if approve:
        UserAdmin(db).grant(actor, user_id, ROLE)          # recorded in the audit log as a role grant
    with db.begin() as c:
        c.execute(R.update().where(R.c.user_id == user_id).values(status="approved" if approve else "declined", decided_at=T.utcnow(), decided_by=actor))
        audit.record(c, actor, "access.approve" if approve else "access.decline", "user", user_id, {"role": ROLE})
