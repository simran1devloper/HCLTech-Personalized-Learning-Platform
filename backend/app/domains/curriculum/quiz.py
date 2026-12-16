"""The short quiz that closes a module. Questions come from the question bank (no model call) and are graded on the server.

It decides module completion and, through the stored concept results, how the module is personalised. It is not proficiency evidence: it is taken
straight after reading, from a small pool, and can be repeated."""
from __future__ import annotations

import hashlib
import random
import uuid

from app.core.exceptions import ConflictError
from app.domains.curriculum.data import Curriculum, Module

KIND = "module_quiz"
SIZE = 5
PASS_PCT = 70.0


def _finished(c, user_id: str, topics: list[str]) -> list[dict]:
    rows, _ = c.assessments.list_sessions(user_id, KIND, limit=500)
    return [r for r in rows if (r["topic"] or "").lower() in topics and r["status"] == "completed"]


def passed_topics(c, user_id: str) -> set[str]:
    """Lower-cased module topics whose quiz the learner has passed."""
    rows, _ = c.assessments.list_sessions(user_id, KIND, limit=500)
    return {(r["topic"] or "").lower() for r in rows if r["status"] == "completed" and (r["score"] or 0) >= PASS_PCT}


def passed(cur: Curriculum, m: Module, topics: set[str]) -> bool:
    return any(t in topics for t in cur.topics_of(m))


def pool_of(c, cur: Curriculum, m: Module) -> list[str]:
    """Ids of the bank questions that can appear in this module's quiz."""
    skill = c.registry.resolve(cur.skill_slug, 1.0)
    return sorted(q["id"] for q in c.assessments.candidates(skill.skill_id) if q["concept"] in m.concepts) if skill else []


def start(c, user_id: str, cur: Curriculum, m: Module) -> str:
    """The open quiz of this module if there is one, otherwise a new one that prefers questions not asked recently."""
    skill = c.registry.resolve(cur.skill_slug, 1.0)
    pool = pool_of(c, cur, m)
    if not pool:
        raise ConflictError("there are no quiz questions for this module yet")
    topic = cur.topic(m)
    ref = hashlib.sha256(f"{user_id}|{topic}|{len(_finished(c, user_id, cur.topics_of(m)))}".encode()).hexdigest()
    rng = random.Random(ref)
    rng.shuffle(pool)
    recent = c.assessments.recently_assigned(user_id, skill.skill_id)
    pool.sort(key=lambda i: i in recent)          # stable: unseen questions first, still in shuffled order
    full = c.assessments.full(pool[:SIZE])
    snaps = [c.bank.snapshot(full[i], rng) for i in pool[:SIZE]]
    attempt_id, _ = c.assessments.create_attempt(attempt_id=str(uuid.uuid4()), user_id=user_id, skill_id=skill.skill_id, questions=snaps,
                                                 difficulty_level="intermediate", idempotency_key="mq:" + ref[:60], kind=KIND, topic=topic,
                                                 generation_source="question_bank")
    return attempt_id
