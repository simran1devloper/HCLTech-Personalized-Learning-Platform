"""Practical tasks: a suggested hands-on exercise per skill.

The app cannot run or check the learner's work, so "done" is the learner's own claim. It is therefore recorded and shown, and nothing else:
it never adds proficiency evidence, completes a roadmap milestone or unlocks a skill. Nothing here calls a model."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.v1.history_routes import _session_or_404
from app.core.container import Container, get_container
from app.core.exceptions import NotFoundError, ValidationFailure
from app.core.security import rate_limited_user
from app.domains.curriculum.service import level_for
from app.domains.practical_tasks.catalogue import TASKS, Task
from app.domains.practical_tasks.projects import Milestone
from app.infrastructure.database.task_store import TaskStore

router = APIRouter(prefix="/api/v1", tags=["practical-tasks"])
U = Depends(rate_limited_user)
C = Depends(get_container)


class ProgressIn(BaseModel):
    checked: list[int] = Field(default_factory=list, max_length=20)
    link: str = Field("", max_length=500)
    note: str = Field("", max_length=2000)
    decisions: str = Field("", max_length=2000)
    challenges: str = Field("", max_length=2000)
    learnings: str = Field("", max_length=2000)
    done: bool = False

    @field_validator("link")
    @classmethod
    def web_link(cls, v: str) -> str:
        v = v.strip()
        if v and not v.lower().startswith(("https://", "http://")):
            raise ValueError("the link must start with http:// or https://")
        return v


def _task(c: Container, skill_id: str) -> Task:
    skill = c.explorer.static().skills.get(skill_id)
    if not skill or skill.slug not in TASKS:
        raise NotFoundError("there is no practical task for this skill")
    return TASKS[skill.slug]


def _status(row: dict | None) -> str:
    if row and row["done"]:
        return "done"
    return "in_progress" if row and (row["checked"] or row["link"] or row["note"] or row.get("decisions") or row.get("challenges") or row.get("learnings")) else "not_started"


def _summary(skill_id: str, task: Task, row: dict | None) -> dict:
    return {"skill_id": skill_id, "skill_name": task.skill_name, "title": task.title, "hours": task.hours, "status": _status(row)}


LEVELS = ("Beginner", "Intermediate", "Expert")
CAPABILITIES = {"attachments": False, "review": False, "verification": False}     # none exists: the page says so instead of implying it


def _level(c: Container, user: str, skill_id: str) -> str:
    """The learner's measured level in this skill; an unassessed learner is treated as a beginner."""
    try:
        node = c.explorer.evaluate(user, None).nodes[skill_id]
    except (KeyError, AttributeError):
        return "Beginner"
    return level_for({"current": node.proficiency, "assessed": node.evidence_count > 0})[0]


def _milestone(i: int, title: str, m: Milestone | None, level: str, done: bool) -> dict:
    out = {"index": i, "title": title, "done": done, "objective": "", "minutes": 0, "concepts": [], "steps": [], "expected": "", "acceptance": [],
           "hints": [], "starter": "", "constraints": [], "resources": []}
    if m is None:
        return out
    out.update(objective=m.objective, minutes=m.minutes, concepts=list(m.concepts), expected=m.expected, acceptance=list(m.acceptance),
               resources=[{"title": t, "url": u} for t, u in m.resources])
    if level != "Expert":                              # detail adapts to the learner: a beginner is walked through it, an expert gets constraints
        out["steps"] = list(m.steps)
    if level == "Beginner":
        out.update(hints=list(m.hints), starter=m.starter)
    else:
        out["constraints"] = list(m.constraints)
    return out


def _detail(skill_id: str, task: Task, row: dict | None, level: str = "Beginner") -> dict:
    row = row or {}
    checked = set(row.get("checked") or [])
    rich = bool(task.milestones)
    titles = [m.title for m in task.milestones] if rich else list(task.requirements)
    milestones = [_milestone(i, t, task.milestones[i] if rich else None, level, i in checked) for i, t in enumerate(titles)]
    done = bool(row.get("done"))
    return {**_summary(skill_id, task, row or None), "brief": task.brief, "requirements": list(task.requirements),
            "checked": sorted(checked), "link": row.get("link") or "", "note": row.get("note") or "",
            "decisions": row.get("decisions") or "", "challenges": row.get("challenges") or "", "learnings": row.get("learnings") or "",
            "completed_at": row["completed_at"].isoformat() if row.get("completed_at") else None,
            "rich": rich, "level": level, "difficulty": task.difficulty, "scenario": task.scenario, "outcome": task.outcome,
            "technologies": list(task.technologies), "milestones": milestones, "deliverables": _deliverables(task),
            "submission": {"status": "submitted" if done else "not_submitted", "submitted_at": row["completed_at"].isoformat() if done and row.get("completed_at") else None},
            "capabilities": CAPABILITIES}


def _deliverables(task: Task) -> list[dict]:
    if task.deliverables:
        return [{"key": d.key, "label": d.label, "required": d.required, "needs": d.needs, "hint": d.hint} for d in task.deliverables]
    return [{"key": "work", "label": "Your finished work", "required": True, "needs": "any", "hint": "A link to it, or a short description of what you made"}]


def _missing(task: Task, link: str, note: str, decisions: str, learnings: str) -> list[str]:
    """Required deliverables the written submission does not cover yet."""
    have = {"links": bool(link), "repository": bool(link), "notes": bool(note), "decisions": bool(decisions), "learnings": bool(learnings), "any": bool(link or note)}
    return [d["label"] for d in _deliverables(task) if d["required"] and not have.get(d["needs"], False)]


@router.get("/practical-tasks")
def list_tasks(user: str = U, c: Container = C):
    saved = TaskStore(c.history.db).all(user)
    return {"items": [_summary(sid, TASKS[s.slug], saved.get(sid)) for sid, s in c.explorer.static().skills.items() if s.slug in TASKS]}


@router.get("/practical-tasks/{skill_id}")
def get_task(skill_id: str, user: str = U, c: Container = C):
    return _detail(skill_id, _task(c, skill_id), TaskStore(c.history.db).get(user, skill_id), _level(c, user, skill_id))


@router.put("/practical-tasks/{skill_id}")
def save_task(skill_id: str, body: ProgressIn, user: str = U, c: Container = C):
    task = _task(c, skill_id)
    checked = sorted(set(body.checked))
    if any(i < 0 or i >= len(task.requirements) for i in checked):
        raise ValidationFailure("unknown requirement")
    note = body.note.strip()
    decisions, challenges, learnings = body.decisions.strip(), body.challenges.strip(), body.learnings.strip()
    if body.done:
        if len(checked) < len(task.requirements):
            raise ValidationFailure("complete every milestone before submitting the project")
        if not task.deliverables and not (body.link or note):
            raise ValidationFailure("add a link or a note to submit the project")
        if missing := _missing(task, body.link, note, decisions, learnings):
            raise ValidationFailure("the submission still needs: " + ", ".join(missing))
    store = TaskStore(c.history.db)
    store.save(user, skill_id, checked=checked, link=body.link, note=note, done=body.done, decisions=decisions, challenges=challenges, learnings=learnings)
    return _detail(skill_id, task, store.get(user, skill_id), _level(c, user, skill_id))


@router.get("/content-sessions/{session_id}/practical-task")
def task_for_session(session_id: str, user: str = U, c: Container = C):
    """Which task belongs to this study guide's skill, if any."""
    s = _session_or_404(c, user, session_id)
    topic = ((s.get("metadata") or {}).get("plan") or {}).get("skill") or s["topic"]
    found = c.courses.for_topic(topic)
    if found:       # a course module: the skill's project belongs after the last module, not after every one
        cur, module = found
        skill = c.registry.resolve(cur.skill_slug, 1.0) if module is cur.modules[-1] else None
    else:
        skill = c.bank.resolve_skill(topic)
    task = TASKS.get(skill.slug) if skill else None
    return _summary(skill.skill_id, task, TaskStore(c.history.db).get(user, skill.skill_id)) if task else {"skill_id": None}
