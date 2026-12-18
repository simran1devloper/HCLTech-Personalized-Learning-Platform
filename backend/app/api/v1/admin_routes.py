"""Admin API (/api/v1/admin). Deny by default: the access-role requirement is attached to each router, so a route cannot be added without one.

``staff`` = admins and reviewers (catalogue, question moderation); ``admins`` = administrators only (people, audit). Reviewers also read performance and submitted projects."""
from __future__ import annotations

import time
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.extra_routes import analytics_summary
from app.core import access
from app.core.config import AppSettings, get_settings
from app.core.container import Container, get_container
from app.core.exceptions import ForbiddenError
from app.core.security import _bearer, decode_token, get_limiter
from app.domains.admin import access_requests
from app.domains.admin.submissions import submissions
from app.domains.admin import audit
from app.domains.admin.catalogue import CatalogueAdmin
from app.domains.admin.courses import CourseAdmin
from app.domains.admin.performance import PerformanceAdmin
from app.domains.admin.questions import QuestionAdmin
from app.domains.admin.users import UserAdmin
from app.infrastructure.database.roles import RoleRepository


class AdminSessionExpired(access.Unauthorized):
    code = "admin_session_expired"


def require_role(*allowed: str):
    def dependency(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer), s: AppSettings = Depends(get_settings),
                   c: Container = Depends(get_container)) -> str:
        if creds is None:
            raise access.Unauthorized("missing bearer token")
        payload = decode_token(creds.credentials, s)
        access.invalidate(str(payload["sub"]))          # admin requests always read the current account state
        user_id = access.ensure_account(payload)
        if s.has_public_secret:                         # anyone could forge an admin sign-in with a published key
            raise ForbiddenError("Administration is switched off while SECRET_KEY is a sample value. Set a new SECRET_KEY and sign in again.")
        held = RoleRepository(c.store.db).roles_of(user_id)
        if not held & set(allowed):
            raise ForbiddenError("You do not have access to this page.")
        if time.time() - float(payload.get("iat", 0)) > s.ADMIN_SESSION_HOURS * 3600:
            raise AdminSessionExpired("Please sign in again to use the administration screens.")
        get_limiter().check(f"{user_id}:{request.url.path}")
        return user_id
    return dependency


ADMIN, STAFF = require_role("admin"), require_role("admin", "reviewer")
admins = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(ADMIN)])
staff = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(STAFF)])
C = Depends(get_container)
Admin, Staff = Depends(ADMIN), Depends(STAFF)       # the signed-in actor (FastAPI resolves the dependency once per request)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StatusIn(Strict):
    status: Literal["active", "disabled"]


class DeleteUserIn(Strict):
    confirm_email: str = Field(min_length=3, max_length=320)


Level = Literal["admin", "reviewer"]


class SkillIn(Strict):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field("", max_length=2000)
    category: str = Field("general", min_length=2, max_length=80)
    difficulty: int = Field(2, ge=1, le=5)
    estimated_hours: float = Field(10, gt=0, le=2000)
    aliases: list[str] = Field(default_factory=list, max_length=30)
    status: Literal["active", "proposed", "deprecated"] = "active"


class SkillPatch(Strict):
    name: str | None = Field(None, min_length=2, max_length=120)
    description: str | None = Field(None, max_length=2000)
    category: str | None = Field(None, min_length=2, max_length=80)
    difficulty: int | None = Field(None, ge=1, le=5)
    estimated_hours: float | None = Field(None, gt=0, le=2000)
    aliases: list[str] | None = Field(None, max_length=30)
    status: Literal["active", "proposed", "deprecated"] | None = None


class MergeIn(Strict):
    into: str = Field(min_length=1, max_length=64)


class PrerequisiteIn(Strict):
    min_proficiency: float = Field(2, ge=0, le=5)


class RequirementIn(Strict):
    skill_id: str = Field(min_length=1, max_length=64)
    target_level: float = Field(ge=0, le=5)
    importance: float = Field(1, ge=0, le=1)
    critical: bool = False


class RoleIn(Strict):
    title: str = Field(min_length=2, max_length=120)
    description: str = Field("", max_length=2000)
    requirements: list[RequirementIn] = Field(min_length=1, max_length=60)


class RolePatch(Strict):
    title: str | None = Field(None, min_length=2, max_length=120)
    description: str | None = Field(None, max_length=2000)
    status: Literal["active", "archived"] | None = None
    requirements: list[RequirementIn] | None = Field(None, min_length=1, max_length=60)


class QuestionPatch(Strict):
    question_text: str | None = Field(None, max_length=1500)
    options: list[str] | None = Field(None, max_length=8)
    correct: list[int] | None = Field(None, max_length=8)
    explanation: str | None = Field(None, max_length=4000)
    difficulty: int | None = Field(None, ge=1, le=5)
    concept: str | None = Field(None, max_length=120)
    subtopic: str | None = Field(None, max_length=120)
    code_snippet: str | None = Field(None, max_length=4000)
    status: Literal["validated", "deprecated"] | None = None


class BulkStatusIn(Strict):
    ids: list[str] = Field(min_length=1, max_length=200)
    status: Literal["validated", "deprecated"]


# ================================================================== users (admin)
@admins.get("/users")
def list_users(q: str | None = Query(None, max_length=80), role: Level | None = None, status: Literal["active", "disabled"] | None = None,
               offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=200), c: Container = C):
    items, total = UserAdmin(c.store.db).search(q=q, role=role, status=status, offset=offset, limit=limit)
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@admins.get("/users/{user_id}")
def get_user(user_id: str, c: Container = C):
    return UserAdmin(c.store.db).detail(user_id)


@admins.patch("/users/{user_id}")
def set_user_status(user_id: str, body: StatusIn, actor: str = Admin, c: Container = C):
    return UserAdmin(c.store.db).set_status(actor, user_id, body.status)


@admins.put("/users/{user_id}/roles/{role}")
def grant_role(user_id: str, role: Level, actor: str = Admin, c: Container = C):
    return UserAdmin(c.store.db).grant(actor, user_id, role)


@admins.delete("/users/{user_id}/roles/{role}")
def revoke_role(user_id: str, role: Level, actor: str = Admin, c: Container = C):
    return UserAdmin(c.store.db).revoke(actor, user_id, role)


@admins.post("/users/{user_id}/revoke-sessions", status_code=204)
def revoke_sessions(user_id: str, actor: str = Admin, c: Container = C):
    UserAdmin(c.store.db).revoke_sessions(actor, user_id)
    return Response(status_code=204)


@admins.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: str, body: DeleteUserIn, actor: str = Admin, c: Container = C):
    UserAdmin(c.store.db).delete(actor, user_id, body.confirm_email)
    return Response(status_code=204)


# ================================================================== performance and submissions (admin and reviewer; every view is recorded)
def _viewed(c: Container, actor: str, action: str, entity: str, entity_ids: list[str], details: dict | None = None) -> None:
    with c.store.db.begin() as conn:
        for i in entity_ids:
            audit.record(conn, actor, action, entity, i, details)


@staff.get("/users/{user_id}/performance")
def user_performance(user_id: str, actor: str = Staff, c: Container = C):
    """The same figures the learner sees on their own analytics page."""
    user = UserAdmin(c.store.db).detail(user_id)
    attempts = []
    for kind in ("assessment", "diagnostic"):
        rows, _ = c.store.list_attempts(user_id, 50, kind=kind)
        attempts += [{"attempt_id": a.attempt_id, "kind": kind, "skill_id": a.skill_id, "status": a.status, "started_at": a.started_at.isoformat(),
                      "completed_at": a.completed_at.isoformat() if a.completed_at else None, "questions": len(a.question_ids),
                      "score": round(sum(r["earned"] for r in a.results) / len(a.results), 3) if a.status == "completed" and a.results else None}
                     for a in rows]
    names = {s.skill_id: s.name for s in c.registry.repo.list(limit=100000)[0]}
    for a in attempts:
        a["skill"] = names.get(a["skill_id"], a["skill_id"])
    summary = analytics_summary(user=user_id, c=c)
    _viewed(c, actor, "performance.view", "user", [user_id])
    return {"user": user, "summary": summary, "attempts": sorted(attempts, key=lambda a: a["started_at"], reverse=True)}


@staff.get("/performance")
def ranking(scope: Literal["role", "skill"], id: str = Query(min_length=1, max_length=80),
            tab: Literal["readiness", "proficiency", "improvement", "engagement"] = "improvement", days: int = Query(30, ge=7, le=365),
            include_disabled: bool = False, actor: str = Staff, c: Container = C):
    out = PerformanceAdmin(c).ranking(scope=scope, ident=id, tab=tab, days=days, include_disabled=include_disabled)
    _viewed(c, actor, "performance.rank", scope, [id], {"tab": tab, "days": days, "learners": out["learners"]})
    return out


@staff.get("/performance/compare")
def compare(users: list[str] = Query(min_length=2, max_length=4), role: str | None = Query(None, max_length=80), days: int = Query(30, ge=7, le=365),
            actor: str = Staff, c: Container = C):
    out = PerformanceAdmin(c).compare(users, role_slug=role, days=days)
    _viewed(c, actor, "performance.compare", "user", [x["user_id"] for x in out["learners"]], {"days": days})
    return out


@admins.get("/access-requests")
def list_access_requests(c: Container = C):
    return {"items": access_requests.pending(c.store.db)}


@admins.post("/access-requests/{user_id}/{decision}", status_code=204)
def decide_access_request(user_id: str, decision: Literal["approve", "decline"], actor: str = Admin, c: Container = C):
    access_requests.decide(c.store.db, actor, user_id, decision == "approve")
    return Response(status_code=204)


@staff.get("/submissions")
def list_submissions(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100), actor: str = Staff, c: Container = C):
    items, total = submissions(c, offset=offset, limit=limit)
    if items:
        _viewed(c, actor, "submissions.view", "user", sorted({i["user_id"] for i in items}))
    return {"items": items, "total": total, "offset": offset, "limit": limit}


@admins.get("/audit")
def audit_log(actor: str | None = Query(None, max_length=64), action: str | None = Query(None, max_length=40), offset: int = Query(0, ge=0),
              limit: int = Query(50, ge=1, le=200), c: Container = C):
    items, total = audit.entries(c.store.db, actor=actor, action=action, offset=offset, limit=limit)
    return {"items": items, "total": total, "offset": offset, "limit": limit}


# ================================================================== skills (admin and reviewer)
@staff.get("/skills")
def list_skills(q: str | None = Query(None, max_length=80), status: Literal["active", "proposed", "deprecated"] | None = None,
                offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=500), c: Container = C):
    return CatalogueAdmin(c).skills(q=q, status=status, offset=offset, limit=limit)


@staff.post("/skills", status_code=201)
def create_skill(body: SkillIn, actor: str = Staff, c: Container = C):
    return CatalogueAdmin(c).create_skill(actor, body.model_dump())


@staff.patch("/skills/{skill_id}")
def update_skill(skill_id: str, body: SkillPatch, actor: str = Staff, c: Container = C):
    return CatalogueAdmin(c).update_skill(actor, skill_id, body.model_dump(exclude_none=True))


@staff.delete("/skills/{skill_id}", status_code=204)
def delete_skill(skill_id: str, actor: str = Staff, c: Container = C):
    CatalogueAdmin(c).delete_skill(actor, skill_id)
    return Response(status_code=204)


@staff.post("/skills/{skill_id}/merge")
def merge_skill(skill_id: str, body: MergeIn, actor: str = Staff, c: Container = C):
    return CatalogueAdmin(c).merge_skill(actor, skill_id, body.into)


@staff.put("/skills/{skill_id}/prerequisites/{prerequisite_id}", status_code=204)
def set_prerequisite(skill_id: str, prerequisite_id: str, body: PrerequisiteIn, actor: str = Staff, c: Container = C):
    CatalogueAdmin(c).set_prerequisite(actor, skill_id, prerequisite_id, body.min_proficiency)
    return Response(status_code=204)


@staff.delete("/skills/{skill_id}/prerequisites/{prerequisite_id}", status_code=204)
def remove_prerequisite(skill_id: str, prerequisite_id: str, actor: str = Staff, c: Container = C):
    CatalogueAdmin(c).remove_prerequisite(actor, skill_id, prerequisite_id)
    return Response(status_code=204)


# ================================================================== career roles (admin and reviewer)
@staff.get("/career-roles")
def list_roles(c: Container = C):
    return {"items": CatalogueAdmin(c).roles()}


@staff.post("/career-roles", status_code=201)
def create_role(body: RoleIn, actor: str = Staff, c: Container = C):
    return CatalogueAdmin(c).create_role(actor, body.title, body.description, [r.model_dump() for r in body.requirements])


@staff.patch("/career-roles/{slug}")
def update_role(slug: str, body: RolePatch, actor: str = Staff, c: Container = C):
    return CatalogueAdmin(c).update_role(actor, slug, title=body.title, description=body.description, status=body.status,
                                         requirements=None if body.requirements is None else [r.model_dump() for r in body.requirements])


@staff.delete("/career-roles/{slug}")
def delete_role(slug: str, actor: str = Staff, c: Container = C):
    return {"result": CatalogueAdmin(c).delete_role(actor, slug)}


# ================================================================== skill courses (admin and reviewer)
class ModuleIn(Strict):
    key: str | None = Field(None, max_length=120)      # set for an existing module, so renaming keeps learners' work linked
    title: str = Field(min_length=2, max_length=60)
    topics: list[str] = Field(min_length=1, max_length=20)
    concepts: list[str] = Field(default_factory=list, max_length=20)


class CourseIn(Strict):
    modules: list[ModuleIn] = Field(min_length=1, max_length=20)


@staff.get("/courses")
def list_courses(c: Container = C):
    return {"items": CourseAdmin(c).courses()}


@staff.get("/courses/{slug}/concepts")
def course_concepts(slug: str, c: Container = C):
    return {"items": [{"name": k, "questions": v} for k, v in CourseAdmin(c).concepts(slug).items()]}


@staff.put("/courses/{slug}")
def save_course(slug: str, body: CourseIn, actor: str = Staff, c: Container = C):
    return CourseAdmin(c).save(actor, slug, [m.model_dump() for m in body.modules])


@staff.delete("/courses/{slug}")
def reset_course(slug: str, actor: str = Staff, c: Container = C):
    return {"result": CourseAdmin(c).reset(actor, slug)}


# ================================================================== question moderation (admin and reviewer)
@staff.get("/questions")
def list_questions(skill_id: str | None = Query(None, max_length=64), status: Literal["pending", "validated", "rejected", "deprecated"] | None = None,
                   source: str | None = Query(None, max_length=12), difficulty: int | None = Query(None, ge=1, le=5), q: str | None = Query(None, max_length=80),
                   flagged: bool = False, offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=200), c: Container = C):
    return QuestionAdmin(c).search(skill_id=skill_id, status=status, source=source, difficulty=difficulty, q=q, flagged=flagged, offset=offset, limit=limit)


@staff.get("/questions/{question_id}")
def get_question(question_id: str, c: Container = C):
    return QuestionAdmin(c).get(question_id)


@staff.patch("/questions/{question_id}")
def update_question(question_id: str, body: QuestionPatch, actor: str = Staff, c: Container = C):
    return QuestionAdmin(c).update(actor, question_id, body.model_dump(exclude_none=True))


@staff.post("/questions/bulk-status")
def bulk_status(body: BulkStatusIn, actor: str = Staff, c: Container = C):
    return QuestionAdmin(c).bulk_status(actor, body.ids, body.status)
