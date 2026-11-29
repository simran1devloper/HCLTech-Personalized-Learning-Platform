"""Question moderation. Questions that pass the automatic checks are served without approval; staff edit, retire or restore them afterwards.
Past attempts keep their own copy of each question, so changes never alter earlier results."""
from __future__ import annotations

from sqlalchemy import Integer, and_, cast, func, or_, select, update

from app.core.container import Container
from app.core.exceptions import ConflictError, NotFoundError, ValidationFailure
from app.domains.admin import audit
from app.domains.assessments.bank.validation import content_hash, quality_score, validate_question
from app.infrastructure.database import tables as T

B, AQ = T.assessment_question_bank, T.assessment_attempt_questions
FLAG_MIN_ANSWERS, FLAG_LOW, FLAG_HIGH = 10, 0.2, 0.95
EDITABLE = ("question_text", "options", "correct", "explanation", "difficulty", "concept", "subtopic", "code_snippet")


def _stats():
    right = func.sum(cast(AQ.c.is_correct, Integer))
    return (select(AQ.c.question_id, func.count(AQ.c.is_correct).label("answered"), func.coalesce(right, 0).label("correct_count"))
            .where(AQ.c.is_correct.is_not(None)).group_by(AQ.c.question_id).subquery())


def _out(r, skill: str, answered: int, right: int, *, full: bool) -> dict:
    rate = round(right / answered, 3) if answered else None
    flag = None
    if answered >= FLAG_MIN_ANSWERS:
        flag = "rarely_correct" if rate <= FLAG_LOW else "almost_always_correct" if rate >= FLAG_HIGH else None
    out = {"id": r.id, "skill_id": r.skill_id, "skill": skill, "concept": r.concept, "question_text": r.question_text, "question_type": r.question_type,
           "difficulty": r.difficulty, "status": r.validation_status, "source": r.source_type, "quality_score": r.quality_score, "version": r.version,
           "answered": answered, "correct_rate": rate, "flag": flag}
    if full:
        out.update(subtopic=r.subtopic, options=r.options, correct=r.correct_answer, explanation=r.explanation, code_snippet=r.code_snippet,
                   code_language=r.code_language)
    return out


class QuestionAdmin:
    def __init__(self, c: Container):
        self.c, self.db = c, c.store.db

    def search(self, *, skill_id: str | None = None, status: str | None = None, source: str | None = None, difficulty: int | None = None,
               q: str | None = None, flagged: bool = False, offset: int = 0, limit: int = 25) -> dict:
        st, s = _stats(), T.skills
        where = [cond for cond, on in ((B.c.skill_id == skill_id, skill_id), (B.c.validation_status == status, status), (B.c.source_type == source, source),
                                       (B.c.difficulty == difficulty, difficulty)) if on]
        if q:
            where.append(func.lower(B.c.question_text).contains(q.strip().lower(), autoescape=True))
        if flagged:
            where.append(and_(st.c.answered >= FLAG_MIN_ANSWERS, or_(st.c.correct_count <= FLAG_LOW * st.c.answered, st.c.correct_count >= FLAG_HIGH * st.c.answered)))
        joined = B.join(s, s.c.skill_id == B.c.skill_id).outerjoin(st, st.c.question_id == B.c.id)
        with self.db.begin() as c:
            total = c.execute(select(func.count()).select_from(joined).where(*where)).scalar_one()
            rows = c.execute(select(B, s.c.name.label("skill_name"), st.c.answered, st.c.correct_count).select_from(joined).where(*where)
                             .order_by(B.c.updated_at.desc(), B.c.id).offset(offset).limit(limit)).all()
        return {"total": int(total), "offset": offset, "limit": limit,
                "items": [_out(r, r.skill_name, int(r.answered or 0), int(r.correct_count or 0), full=False) for r in rows]}

    def get(self, question_id: str) -> dict:
        st, s = _stats(), T.skills
        with self.db.begin() as c:
            r = c.execute(select(B, s.c.name.label("skill_name"), st.c.answered, st.c.correct_count)
                          .select_from(B.join(s, s.c.skill_id == B.c.skill_id).outerjoin(st, st.c.question_id == B.c.id)).where(B.c.id == question_id)).first()
        if not r:
            raise NotFoundError("question not found")
        return _out(r, r.skill_name, int(r.answered or 0), int(r.correct_count or 0), full=True)

    @staticmethod
    def _as_input(q: dict, cognitive_level: str) -> dict:
        return {**q, "cognitive_level": cognitive_level}

    def update(self, actor: str, question_id: str, changes: dict) -> dict:
        """Edit content and/or retire ('deprecated') or restore ('validated'). Anything served again must pass the automatic checks."""
        with self.db.begin() as c:
            row = c.execute(select(B).where(B.c.id == question_id)).first()
        if not row:
            raise NotFoundError("question not found")
        before = {"question_text": row.question_text, "options": row.options, "correct": row.correct_answer, "explanation": row.explanation,
                  "difficulty": row.difficulty, "concept": row.concept, "subtopic": row.subtopic, "code_snippet": row.code_snippet}
        edits = {k: v for k, v in changes.items() if k in EDITABLE and v is not None and v != before[k]}
        status = changes.get("status") or row.validation_status
        if changes.get("status") not in (None, "validated", "deprecated"):
            raise ValidationFailure("a question can be retired ('deprecated') or restored ('validated')")
        merged = {**before, **edits, "question_type": row.question_type, "code_language": row.code_language}
        restoring = status == "validated" and row.validation_status != "validated"
        if edits or restoring:
            problems = validate_question(self._as_input(merged, row.cognitive_level), code_language=row.code_language)
            if problems:
                raise ValidationFailure("The question does not pass the checks: " + "; ".join(problems), details={"problems": problems})
        if not edits and status == row.validation_status:
            return self.get(question_id)
        values: dict = {"validation_status": status, "is_active": status == "validated", "updated_at": T.utcnow()}
        if edits:
            columns = {("correct_answer" if k == "correct" else k): v for k, v in edits.items()}
            digest = content_hash(merged["question_text"], merged["code_snippet"])
            scored = {**merged, "solution_approach": row.solution_approach, "practical_example": row.practical_example}
            values.update(columns, content_hash=digest, version=row.version + 1, quality_score=quality_score(scored))
        with self.db.begin() as c:
            if edits and c.execute(select(B.c.id).where(B.c.skill_id == row.skill_id, B.c.content_hash == values["content_hash"], B.c.id != question_id)).first():
                raise ConflictError("this skill already has an identical question")
            c.execute(update(B).where(B.c.id == question_id).values(**values))
            details = {k: {"before": before[k], "after": v} for k, v in edits.items()}
            if status != row.validation_status:
                details["status"] = {"before": row.validation_status, "after": status}
            audit.record(c, actor, "question.update" if edits else f"question.{'retire' if status == 'deprecated' else 'restore'}", "question", question_id, details)
        self.c.bank.invalidate()
        return self.get(question_id)

    def bulk_status(self, actor: str, ids: list[str], status: str) -> dict:
        done, failed = [], []
        for qid in dict.fromkeys(ids):
            try:
                self.update(actor, qid, {"status": status})
                done.append(qid)
            except (NotFoundError, ValidationFailure) as e:
                failed.append({"id": qid, "reason": e.message})
        return {"updated": len(done), "failed": failed}
