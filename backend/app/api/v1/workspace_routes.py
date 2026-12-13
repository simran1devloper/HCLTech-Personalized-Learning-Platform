"""Study workspace API: per-learner reading state (understood / bookmark / note), the generation pipeline report, and per-section knowledge checks.

Only the first knowledge check of a section calls a model: its questions are written from the section's text, saved with the session and reused. They use the
attempt tables (kind='knowledge_check', so they never appear in Assessments or Diagnostic history and never feed proficiency); answers stay on the server until submission. Ownership is enforced by the stores (a foreign id is a plain 404)."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.v1.assessment_routes import _own, _snapshots, _view, grade_and_finalize
from app.api.v1.history_routes import _order, _session_or_404
from app.core.config import get_settings
from app.core.container import Container, get_container
from app.core.exceptions import NotFoundError
from app.core.security import limit, rate_limited_user
from app.domains.assessments import section_check
from app.domains.assessments.bank import generator
from app.observability.metrics import metrics
from services import session_generation as sg

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["study-workspace"])
C = Depends(get_container)
U = Depends(rate_limited_user)


class StateIn(BaseModel):
    understood: bool | None = None
    bookmarked: bool | None = None
    note: str | None = Field(None, max_length=5000)
    opened: bool = False                      # the learner opened the section (reading progress)


class CheckIn(BaseModel):
    round: int = Field(0, ge=0, le=50)       # a new round gives a fresh set; the same round is idempotent (refresh safe)
    n: int = Field(3, ge=1, le=5)


class CheckSubmit(BaseModel):
    answers: dict = Field(default_factory=dict, max_length=10)


def _valid_key(session: dict, key: str) -> bool:
    return key in _order(session) or sg.is_known_section(key)


@router.get("/content-sessions/{session_id}/state")
def get_state(session_id: str, user: str = U, c: Container = C):
    s = _session_or_404(c, user, session_id)
    st = c.history.get_states(user, session_id) or {}
    order = _order(s)
    core = [k for k in order]
    done = sum(1 for k in core if st.get(k, {}).get("understood"))
    read = sum(1 for k in core if st.get(k, {}).get("opened_at"))
    return {"sections": st, "progress": {"total": len(core), "understood": done, "opened": read, "bookmarked": sum(1 for v in st.values() if v["bookmarked"]),
                                          "understood_pct": round(100 * done / len(core)) if core else 0, "reading_pct": round(100 * read / len(core)) if core else 0}}


@router.put("/content-sessions/{session_id}/sections/{section_key}/state")
def put_state(session_id: str, section_key: str, body: StateIn, user: str = U, c: Container = C):
    s = _session_or_404(c, user, session_id)
    if not _valid_key(s, section_key):
        raise NotFoundError("section not found")
    r = c.history.set_state(user, session_id, section_key, understood=body.understood, bookmarked=body.bookmarked, note=body.note, opened=body.opened)
    if r is None:
        raise NotFoundError("content session not found")
    return r


@router.get("/content-sessions/{session_id}/pipeline")
def pipeline(session_id: str, user: str = U, c: Container = C):
    """What the generation really did, per section: status, reused vs generated, tokens, latency, attempts and the last error. Read-only; no model call."""
    s = _session_or_404(c, user, session_id)
    rows = c.history.pipeline_rows(user, session_id, _order(s)) or []
    done = [r for r in rows if r["status"] == "COMPLETED"]
    gen = [r for r in done if r["source"] == "generated"]
    return {"sections": rows, "active_jobs": len(c.history.jobs_for_session(user, session_id, active_only=True) or []),
            "totals": {"sections": len(rows), "completed": len(done), "generated": len(gen), "reused": len(done) - len(gen), "failed": sum(1 for r in rows if r["status"] == "FAILED"),
                       "input_tokens": sum(r["input_tokens"] for r in rows), "output_tokens": sum(r["output_tokens"] for r in rows),
                       "latency_ms": round(sum(r["latency_ms"] for r in gen))},
            "profile": (s.get("context") or {}).get("profile")}


PER_CALL = 6        # questions written by one model call: two sets of three
MAX_POOL = 18       # "Try another set" stops writing new questions here and starts again from the first
_writing: dict[str, asyncio.Lock] = {}      # a double click must not pay for the same questions twice


async def _questions(c: Container, user: str, session_id: str, section_key: str, topic: str, title: str, content, need: int) -> list[dict]:
    """The section's saved questions, writing more only when fewer than ``need`` exist. A regenerated section starts a new set."""
    version = section_check.content_hash(content)
    async with _writing.setdefault(f"{session_id}:{section_key}", asyncio.Lock()):
        saved = await asyncio.to_thread(c.history.get_check, user, session_id, section_key)
        pool = saved["questions"] if saved and saved.get("hash") == version else []
        if len(pool) >= min(need, MAX_POOL):
            return pool
        limit("generation", f"{user}:knowledge-check", get_settings().GENERATION_RATE_LIMIT_PER_MINUTE)
        try:
            new = await section_check.write_questions(topic, title, section_check.section_text(content), PER_CALL, call=c.bank.call or generator.router_call,
                                                      avoid=[q["question_text"] for q in pool])
        except Exception:  # noqa: BLE001 - the model being unavailable must not break the study page
            log.exception("knowledge check generation failed")
            metrics.inc("knowledge_check_generation_failed_total")
            return pool
        if new:
            pool = [*pool, *new][:MAX_POOL]
            await asyncio.to_thread(c.history.save_check, user, session_id, section_key, {"hash": version, "questions": pool})
        return pool


def _snapshot(q: dict, skill_id: str, rng: random.Random) -> dict:
    """The learner's copy of a question, options shuffled and the answer indices moved with them."""
    order = list(range(len(q["options"])))
    rng.shuffle(order)
    return {"question_id": q["id"], "skill_id": skill_id, "concept": q["concept"], "subtopic": q["concept"], "difficulty": q["difficulty"],
            "question_type": q["question_type"], "cognitive_level": q["cognitive_level"], "prompt": q["question_text"], "code_snippet": q["code_snippet"],
            "options": [q["options"][i] for i in order], "correct": sorted(order.index(i) for i in q["correct"]), "explanation": q["explanation"],
            "solution_approach": "", "practical_example": "", "estimated_time_seconds": 60, "bank_version": 1, "practical": False}


@router.post("/content-sessions/{session_id}/sections/{section_key}/knowledge-check")
async def start_check(session_id: str, section_key: str, body: CheckIn | None = None, user: str = U, c: Container = C):
    """Up to ``n`` questions written from this section's own text. They are written once per section version, saved, and reused."""
    body = body or CheckIn()
    s = await asyncio.to_thread(_session_or_404, c, user, session_id)
    if not _valid_key(s, section_key):
        raise NotFoundError("section not found")
    unavailable = {"available": False, "check_id": None, "questions": []}
    section = await asyncio.to_thread(c.history.get_section, user, session_id, section_key)
    if not section or not section_check.section_text(section["content"]):
        return {**unavailable, "message": "Generate this section first; its questions are written from its text."}
    topic = ((s.get("metadata") or {}).get("plan") or {}).get("skill") or s["topic"]     # a plan's topic is the skill it was built from
    pool = await _questions(c, user, session_id, section_key, topic, section["section_title"], section["content"], (body.round + 1) * body.n)
    if not pool:
        return {**unavailable, "message": "Questions for this section could not be written just now. Please try again."}

    skill = await asyncio.to_thread(c.bank.resolve_skill, topic)
    skill_id = skill.skill_id if skill else "topic"        # a knowledge check never counts toward a skill, so free topics need no catalogue entry
    ref = f"{session_id}:{section_key}:{section_check.content_hash(section['content'])}:{body.round}"
    rng = random.Random(ref)
    chosen = [pool[(body.round * body.n + i) % len(pool)] for i in range(min(body.n, len(pool)))]
    aid, _created = await asyncio.to_thread(c.assessments.create_attempt, attempt_id=str(uuid.uuid4()), user_id=user, skill_id=skill_id,
                                            questions=[_snapshot(q, skill_id, rng) for q in chosen], difficulty_level="intermediate",
                                            idempotency_key="kc:" + hashlib.sha256(ref.encode()).hexdigest(), kind="knowledge_check", topic=topic[:200],
                                            generation_source="ai_generated")
    a = await asyncio.to_thread(c.assessments.attempt_row, user, aid)
    rows = await asyncio.to_thread(_snapshots, c, a)
    metrics.inc("knowledge_check_started_total")
    return {"available": True, "check_id": aid, "status": a["status"], "questions": [_view(r) for r in rows], "answers": {}}


@router.post("/knowledge-checks/{check_id}/submit")
def submit_check(check_id: str, body: CheckSubmit, user: str = U, c: Container = C):
    a = _own(c, user, check_id)
    if a.get("kind") != "knowledge_check":
        raise NotFoundError("knowledge check not found")
    rows = _snapshots(c, a)
    if a["status"] != "completed":
        grade_and_finalize(c, user, a, body.answers, add_evidence=False)
        metrics.inc("knowledge_check_submitted_total")
        rows = c.assessments.attempt_questions(check_id)
    correct = sum(1 for r in rows if r["is_correct"])
    return {"check_id": check_id, "score": correct, "total": len(rows), "passed": bool(rows) and correct / len(rows) >= 0.67,
            "results": [{"question_id": r["question_snapshot"]["question_id"], "correct": bool(r["is_correct"]), "selected": r["selected_answer"],
                         "correct_options": r["question_snapshot"]["correct"], "explanation": r["question_snapshot"]["explanation"]} for r in rows]}
