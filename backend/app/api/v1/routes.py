"""v1 REST API. Thin controllers: validation + authorization here, logic in domains."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, Query

from app.api.v1.schemas import (DiscoverSkillsIn, GoalIn, Page, ResourceDiscoverIn, RoadmapGenerateIn, SkillOut)
from app.core.config import get_settings
from app.core.container import Container, get_container
from app.core.exceptions import NotFoundError
from app.core.security import idempotency, idempotency_key, rate_limited_user
from app.domains.admin import access_requests
from app.domains.learning_intelligence.skill_gap import analyze
from app.domains.roadmap_engine.engine import complete_milestone
from app.domains.roadmap_engine.progress import build_progress, ensure_roadmap, live_roadmap, replan, roadmap_for

router = APIRouter(prefix="/api/v1")
log = logging.getLogger(__name__)
C = Depends(get_container)
U = Depends(rate_limited_user)


def _skill_out(c: Container, s, g=None) -> SkillOut:
    g = g or c.registry.graph()
    return SkillOut(**s.model_dump(mode="json", exclude={"created_at", "updated_at", "estimated_hours"}),
                    prerequisites=sorted(g.direct_prerequisites(s.skill_id)))


def _skill_or_404(c: Container, text: str):
    s = c.registry.repo.get(text) or c.registry.resolve(text)
    if not s:
        raise NotFoundError("skill not found")
    return s


# ---------------- skills ----------------
@router.get("/skills", response_model=Page[SkillOut], tags=["skills"])
def list_skills(category: str | None = None, q: str | None = Query(None, max_length=80), status: str | None = None,
                offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200), user: str = U, c: Container = C):
    items, total = c.registry.repo.list(category=category, status=status, q=q, offset=offset, limit=limit)
    g = c.registry.graph()                  # one read for the whole page of skills
    return Page(items=[_skill_out(c, s, g) for s in items], total=total, offset=offset, limit=limit)


@router.get("/skills/{skill_id}", response_model=SkillOut, tags=["skills"])
def get_skill(skill_id: str, user: str = U, c: Container = C):
    return _skill_out(c, _skill_or_404(c, skill_id))


@router.post("/skills/discover", response_model=list[SkillOut], tags=["skills"])
def discover_skills(body: DiscoverSkillsIn, user: str = U, c: Container = C):
    """Maps free text to canonical skills; unknown names are registered as PROPOSED (never duplicated)."""
    return [_skill_out(c, c.registry.get_or_propose(n)) for n in body.names]


# ---------------- goals & careers ----------------
@router.get("/careers", tags=["careers"])
def list_careers(user: str = U, c: Container = C):
    roles = c.careers.list_roles()
    goals = c.store.list_goals(user)
    if goals and (mine := c.careers.get_role(goals[-1]["role_slug"])) and mine.status == "archived":
        roles = [*roles, mine]                     # a retired role stays visible to the learner who chose it
    return [{"slug": r.slug, "title": r.title, "status": r.status, "requirements": [x.model_dump() for x in r.requirements]} for r in roles]


# the roles the dashboard always lists, even while nobody has chosen them yet
FOCUS_ROLES = ("java-full-stack-developer", "dotnet-full-stack-developer", "automation-test-engineer",
               "sap-basis-consultant", "sap-abap-developer", "network-lan-engineer")


# invented figures for demonstrations; the response says so (sample=true) and the dashboard labels them
SAMPLE_LEARNERS = {"java-full-stack-developer": 420, "dotnet-full-stack-developer": 185, "automation-test-engineer": 240,
                   "sap-basis-consultant": 130, "sap-abap-developer": 165, "network-lan-engineer": 150}
SAMPLE_OTHER = 310


@router.post("/reviewer-access-request", tags=["access"])
def request_reviewer_access(user: str = U, c: Container = C):
    """Asks an administrator for reviewer access. It grants nothing by itself."""
    return {"status": access_requests.ask(c.store.db, user)}


@router.get("/community/roles", tags=["careers"])
def community_roles(user: str = U, c: Container = C):
    """How many learners are upskilling towards each role. Aggregate counts only."""
    sample = get_settings().COMMUNITY_SAMPLE_DATA
    counts = SAMPLE_LEARNERS if sample else c.store.learners_per_role()
    focus = [{"slug": r.slug, "title": r.title, "learners": counts.get(r.slug, 0)} for s in FOCUS_ROLES if (r := c.careers.get_role(s)) and r.status == "active"]
    total = sum(counts.values()) + (SAMPLE_OTHER if sample else 0)
    return {"sample": sample, "total_learners": total, "focus": sorted(focus, key=lambda x: -x["learners"]), "other_learners": total - sum(x["learners"] for x in focus)}


@router.post("/goals", status_code=201, tags=["goals"])
def create_goal(body: GoalIn, user: str = U, c: Container = C):
    chosen = c.careers.get_role(body.role_slug)
    if not chosen or chosen.status != "active":
        raise NotFoundError("unknown career role")
    goal = {"goal_id": str(uuid4()), "role_slug": body.role_slug, "hours_per_week": body.hours_per_week,
            "created_at": datetime.now(timezone.utc).isoformat()}
    saved = c.store.add_goal(user, goal)
    try:
        ensure_roadmap(c, user, body.role_slug, body.hours_per_week)   # the roadmap always follows the saved goal
    except Exception:  # noqa: BLE001 - the goal is saved; the roadmap page can still generate it
        log.exception("could not prepare the roadmap for a new goal")
    return saved


@router.get("/goals", tags=["goals"])
def list_goals(user: str = U, c: Container = C):
    return c.store.list_goals(user)


@router.get("/careers/{slug}/readiness", tags=["careers"])
def readiness(slug: str, user: str = U, c: Container = C):
    role = c.careers.get_role(slug)
    if not role:
        raise NotFoundError("unknown career role")
    return c.careers.readiness(role, c.store.estimates(user))


# assessments live in assessment_routes.py (question bank, attempts, results, skill gaps, learning plans)


# ---------------- proficiency / gaps ----------------
@router.get("/proficiency", tags=["proficiency"])
def proficiency(user: str = U, c: Container = C):
    return {"items": [e.model_dump(mode="json") for e in c.store.estimates(user).values()]}


@router.get("/skill-gaps", tags=["proficiency"])
def skill_gaps(role: str = Query(..., max_length=80), user: str = U, c: Container = C):
    r = c.careers.get_role(role)
    if not r:
        raise NotFoundError("unknown career role")
    skills = {s.skill_id: s for s in c.registry.repo.list(limit=100000)[0]}
    return analyze(c.careers.targets_for(r), c.store.estimates(user), skills, c.registry.graph(), c.registry.min_levels())


# ---------------- roadmaps ----------------
@router.get("/careers/{slug}/roadmap", tags=["roadmaps"])
def career_roadmap(slug: str, user: str = U, c: Container = C):
    """The learner's roadmap for any career, computed on request. Saving a goal is what stores a plan."""
    role = c.careers.get_role(slug)
    if not role:
        raise NotFoundError("unknown career role")
    return live_roadmap(c, user, role)


def _skills(c): return {s.skill_id: s for s in c.registry.repo.list(limit=100000)[0]}


def _own_roadmap(c: Container, user: str, rid: str):
    versions = c.store.roadmap_versions(user, rid)
    if not versions:
        raise NotFoundError("roadmap not found")
    return versions


@router.post("/roadmaps/generate", status_code=201, tags=["roadmaps"])
def generate_roadmap(body: RoadmapGenerateIn, user: str = U, c: Container = C, key: str | None = Depends(idempotency_key)):
    """One roadmap per career: created the first time, otherwise the existing one is brought up to date and returned."""
    if (cached := idempotency.get(user, "roadmaps", key)) is not None:
        return cached
    role = c.careers.get_role(body.role_slug)
    if not role:
        raise NotFoundError("unknown career role")
    rm = ensure_roadmap(c, user, role.slug, body.hours_per_week)
    idempotency.put(user, "roadmaps", key, rm)
    return rm


@router.get("/roadmaps/{roadmap_id}", tags=["roadmaps"])
def get_roadmap(roadmap_id: str, version: int | None = None, user: str = U, c: Container = C):
    versions = _own_roadmap(c, user, roadmap_id)
    if version is None:
        return versions[-1]
    v = next((x for x in versions if x.version == version), None)
    if not v:
        raise NotFoundError("roadmap version not found")
    return v


@router.get("/roadmaps/{roadmap_id}/progress", tags=["roadmaps"])
def roadmap_progress(roadmap_id: str, user: str = U, c: Container = C):
    """Checklist, status and totals for every milestone, derived from stored records. ``active`` means the current goal's roadmap."""
    if roadmap_id == "active":
        goals = c.store.list_goals(user)
        rm = roadmap_for(c, user, goals[-1]["role_slug"]) if goals else None
        if not rm:
            raise NotFoundError("no roadmap for the current goal")
    else:
        rm = _own_roadmap(c, user, roadmap_id)[-1]
    with c.store.db.reading():
        return build_progress(c, user, rm)


@router.post("/roadmaps/{roadmap_id}/replan", tags=["roadmaps"])
def replan_roadmap(roadmap_id: str, user: str = U, c: Container = C):
    prev = _own_roadmap(c, user, roadmap_id)[-1]
    new, diff = replan(c, user, prev, reason="Re-planned")     # a change is stored as a new version; history is retained
    return {"roadmap": new, "changed": new.version != prev.version, "diff": diff}


@router.post("/roadmaps/{roadmap_id}/milestones/{item_id}/complete", tags=["roadmaps"])
def complete(roadmap_id: str, item_id: str, user: str = U, c: Container = C):
    versions = _own_roadmap(c, user, roadmap_id)
    rm = versions[-1]
    m = complete_milestone(rm, item_id, c.store.estimates(user))
    c.store.save_roadmap(rm)
    return m


# ---------------- resources ----------------
@router.post("/resources/discover", tags=["resources"])
async def discover_resources(body: ResourceDiscoverIn, user: str = U, c: Container = C):
    skill = _skill_or_404(c, body.skill)
    est = c.store.estimates(user).get(skill.skill_id)
    ranked = await c.resources.discover(skill.skill_id, [skill.name, *skill.aliases[:2]],
                                        est.proficiency_score if est else None, body.limit)
    return {"items": [{"resource": r, "score": s} for r, s in ranked], "warnings": c.resources.warnings,
            "sources_configured": len(c.resources.adapters)}
