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
from app.domains.practical_tasks.catalogue import TASKS, Task
from app.infrastructure.database.task_store import TaskStore

router = APIRouter(prefix="/api/v1", tags=["practical-tasks"])
U = Depends(rate_limited_user)
C = Depends(get_container)


class ProgressIn(BaseModel):
    checked: list[int] = Field(default_factory=list, max_length=20)
    link: str = Field("", max_length=500)
    note: str = Field("", max_length=2000)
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
    return "in_progress" if row and (row["checked"] or row["link"] or row["note"]) else "not_started"


def _summary(skill_id: str, task: Task, row: dict | None) -> dict:
    return {"skill_id": skill_id, "skill_name": task.skill_name, "title": task.title, "hours": task.hours, "status": _status(row)}


def _detail(skill_id: str, task: Task, row: dict | None) -> dict:
    return {**_summary(skill_id, task, row), "brief": task.brief, "requirements": list(task.requirements),
            "checked": (row or {}).get("checked") or [], "link": (row or {}).get("link") or "", "note": (row or {}).get("note") or "",
            "completed_at": row["completed_at"].isoformat() if row and row["completed_at"] else None}


@router.get("/practical-tasks")
def list_tasks(user: str = U, c: Container = C):
    saved = TaskStore(c.history.db).all(user)
    return {"items": [_summary(sid, TASKS[s.slug], saved.get(sid)) for sid, s in c.explorer.static().skills.items() if s.slug in TASKS]}


@router.get("/practical-tasks/{skill_id}")
def get_task(skill_id: str, user: str = U, c: Container = C):
    return _detail(skill_id, _task(c, skill_id), TaskStore(c.history.db).get(user, skill_id))


@router.put("/practical-tasks/{skill_id}")
def save_task(skill_id: str, body: ProgressIn, user: str = U, c: Container = C):
    task = _task(c, skill_id)
    checked = sorted(set(body.checked))
    if any(i < 0 or i >= len(task.requirements) for i in checked):
        raise ValidationFailure("unknown requirement")
    note = body.note.strip()
    if body.done and (len(checked) < len(task.requirements) or not (body.link or note)):
        raise ValidationFailure("tick every requirement and add a link or a note to mark the task done")
    store = TaskStore(c.history.db)
    store.save(user, skill_id, checked=checked, link=body.link, note=note, done=body.done)
    return _detail(skill_id, task, store.get(user, skill_id))


@router.get("/content-sessions/{session_id}/practical-task")
def task_for_session(session_id: str, user: str = U, c: Container = C):
    """Which task belongs to this study guide's skill, if any."""
    s = _session_or_404(c, user, session_id)
    topic = ((s.get("metadata") or {}).get("plan") or {}).get("skill") or s["topic"]
    skill = c.bank.resolve_skill(topic)
    task = TASKS.get(skill.slug) if skill else None
    return _summary(skill.skill_id, task, TaskStore(c.history.db).get(user, skill.skill_id)) if task else {"skill_id": None}
