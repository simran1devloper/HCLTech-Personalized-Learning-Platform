"""Course modules of a skill: the ordered list with the learner's gap per module, and the study session of one module."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from app.api.v1.assessment_routes import _own, _view, grade_and_finalize
from app.core.container import Container, get_container
from app.core.exceptions import NotFoundError
from app.core.security import rate_limited_user
from app.domains.curriculum import quiz, service
from app.domains.curriculum.data import Curriculum, Module
from services import session_generation as sg

router = APIRouter(prefix="/api/v1/skills", tags=["curriculum"])
session_router = APIRouter(prefix="/api/v1/content-sessions", tags=["curriculum"])
quiz_router = APIRouter(prefix="/api/v1/module-quizzes", tags=["curriculum"])
C = Depends(get_container)
U = Depends(rate_limited_user)


def _curriculum(c: Container, slug: str) -> Curriculum:
    cur = c.courses.get(slug)
    if not cur:
        raise NotFoundError("this skill has no course modules")
    return cur


def _session_of(sessions: dict[str, dict], cur: Curriculum, m: Module) -> dict | None:
    return next((sessions[t] for t in cur.topics_of(m) if t in sessions), None)


def _sessions(c: Container, user: str) -> dict[str, dict]:
    """Newest live study session per topic (``topic_progress`` is newest first)."""
    out: dict[str, dict] = {}
    for r in c.history.topic_progress(user):
        out.setdefault(r["normalized_topic"], r)
    return out


@router.get("/{skill_slug}/modules")
def list_modules(skill_slug: str, user: str = U, c: Container = C):
    cur = c.courses.get(skill_slug)
    if not cur:       # most skills have a single guide: not an error
        return {"skill": skill_slug, "modules": []}
    gap = service.skill_gap(c, user, cur)
    accuracy = service.concept_accuracy(c, user, gap["skill_id"]) if gap["skill_id"] else {}
    sessions = _sessions(c, user)
    passed = quiz.passed_topics(c, user)
    items = []
    for i, m in enumerate(cur.modules):
        status, acc = service.status_of(m, accuracy)
        s = _session_of(sessions, cur, m)
        done = s["completed_sections"] / s["total_sections"] if s and s["total_sections"] else 0.0
        items.append({"position": i + 1, "key": m.key, "title": m.title, "topics": list(m.topics), "gap_status": status, "quiz_accuracy": acc,
                      "session_id": s["id"] if s else None, "progress": round(done, 2), "quiz_passed": quiz.passed(cur, m, passed),
                      "completed": done >= 1 and (quiz.passed(cur, m, passed) or not quiz.pool_of(c, cur, m))})
    # suggested, never locked: the first unfinished module the learner has not already shown they know
    pending = [x for x in items if not x["completed"]]
    nxt = next((x for x in pending if x["gap_status"] != "review"), pending[0] if pending else None)
    return {"skill": cur.skill_slug, "current_level": gap["current"], "target_level": gap["target"], "assessed": gap["assessed"],
            "career_role": gap["role"], "recommended_module": nxt["key"] if nxt else None, "modules": items}


@router.post("/{skill_slug}/modules/{module_key}/session", status_code=201)
def open_module_session(skill_slug: str, module_key: str, response: Response, user: str = U, c: Container = C):
    """The learner's study session for this module (no model call). Generate it with ``/content-sessions/{id}/continue``."""
    cur = _curriculum(c, skill_slug)
    m = next((x for x in cur.modules if x.key == module_key), None)
    if not m:
        raise NotFoundError("unknown module")
    existing = _session_of(_sessions(c, user), cur, m)
    if existing:          # one per module, even if the learner's level has changed since
        response.status_code = 200
        return {**c.history.get_session(user, existing["id"]), "created": False}
    level, score = service.level_for(service.skill_gap(c, user, cur))
    s, created = sg.open_session(c.history, user, cur.topic(m), level, score)
    return {**s, "created": created}


@session_router.get("/{session_id}/module")
def session_module(session_id: str, user: str = U, c: Container = C):
    """Where this study session sits in its course, and the module after it; ``module`` is null for any other session."""
    s = c.history.get_session(user, session_id)
    if not s:
        raise NotFoundError("content session not found")
    found = c.courses.for_topic(s["topic"])
    if not found:
        return {"module": None}
    cur, m = found
    i = cur.modules.index(m)
    nxt = cur.modules[i + 1] if i + 1 < len(cur.modules) else None
    return {"module": {"skill": cur.skill_slug, "skill_name": cur.skill_name, "key": m.key, "title": m.title, "position": i + 1, "total": len(cur.modules), "has_quiz": bool(quiz.pool_of(c, cur, m)),
                       "next": {"key": nxt.key, "title": nxt.title} if nxt else None}}


class QuizSubmit(BaseModel):
    answers: dict[str, int | list[int]] = Field(default_factory=dict, max_length=quiz.SIZE)


def _session_module(c: Container, user: str, session_id: str):
    s = c.history.get_session(user, session_id)
    found = c.courses.for_topic(s["topic"]) if s else None
    if not found:
        raise NotFoundError("course module not found")
    return found


@session_router.post("/{session_id}/module-quiz")
def start_quiz(session_id: str, user: str = U, c: Container = C):
    cur, m = _session_module(c, user, session_id)
    attempt_id = quiz.start(c, user, cur, m)
    return {"quiz_id": attempt_id, "pass_pct": quiz.PASS_PCT, "passed_before": quiz.passed(cur, m, quiz.passed_topics(c, user)),
            "questions": [_view(r) for r in c.assessments.attempt_questions(attempt_id)]}


@quiz_router.post("/{quiz_id}/submit")
def submit_quiz(quiz_id: str, body: QuizSubmit, user: str = U, c: Container = C):
    """Idempotent: a repeated submission returns the stored result."""
    a = _own(c, user, quiz_id)
    if a.get("kind") != quiz.KIND:
        raise NotFoundError("module quiz not found")
    if a["status"] != "completed":
        grade_and_finalize(c, user, a, body.answers, add_evidence=False)
        a = _own(c, user, quiz_id)
    rows = c.assessments.attempt_questions(quiz_id)
    return {"quiz_id": quiz_id, "score": sum(1 for r in rows if r["is_correct"]), "total": len(rows), "passed": (a["score"] or 0) >= quiz.PASS_PCT,
            "results": [{"question_id": r["question_snapshot"]["question_id"], "correct": bool(r["is_correct"]), "selected": r["selected_answer"],
                         "correct_options": r["question_snapshot"]["correct"], "explanation": r["question_snapshot"]["explanation"]} for r in rows]}
