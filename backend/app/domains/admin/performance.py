"""Learner performance and fair comparison. Deterministic: the same estimator and readiness formula the learner sees, no model involved.

Comparison rules:
* only evidence graded by the platform counts (never what a learner submitted about themselves);
* learners are compared on one career role or one skill, never on a mix of unrelated skills;
* below the minimum amount of data a learner is listed but not ranked;
* differences smaller than the tie threshold share a rank.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.container import Container
from app.core.exceptions import NotFoundError, ValidationFailure
from app.domains.learning_intelligence.proficiency import Evidence, EvidenceKind, ProficiencyEstimate, estimate
from app.domains.skill_intelligence.mastery import MANUAL_PREFIX, readiness_value
from app.infrastructure.database import tables as T

THRESHOLDS = {
    "min_assessments": 2,            # graded assessments needed to be ranked on a skill
    "min_confidence": 0.4,
    "min_role_coverage": 0.5,        # share of a role's requirements (by importance) that must be assessed
    "min_improvement_days": 7,
    "similar_level": 0.25,           # proficiency levels (0-5) closer than this are 'similar'
    "similar_readiness": 0.05,       # readiness (0-1)
}
TABS = ("readiness", "proficiency", "improvement", "engagement")
EPS = 1e-9


def is_graded(e: Evidence) -> bool:
    return e.kind != EvidenceKind.SELF_REPORT and not (e.source_id or "").startswith(MANUAL_PREFIX)


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _when(text) -> datetime | None:
    if text is None:
        return None
    return _aware(text if isinstance(text, datetime) else datetime.fromisoformat(text))


def _estimates(evidence: list[Evidence], now: datetime) -> dict[str, ProficiencyEstimate]:
    return {sid: estimate(sid, evidence, now) for sid in {e.skill_id for e in evidence}}


def _assessments(evidence: list[Evidence]) -> int:
    return len({e.source_id or f"{e.skill_id}:{e.occurred_at.isoformat()}" for e in evidence})


class PerformanceAdmin:
    def __init__(self, c: Container):
        self.c, self.db = c, c.store.db

    # ------------------------------------------------------------------ loading (a fixed number of queries, however many learners)
    def _users(self, ids: set[str], include_disabled: bool) -> dict[str, dict]:
        u = T.users
        where = [u.c.id.in_(ids)] if include_disabled else [u.c.id.in_(ids), u.c.status == "active"]
        with self.db.begin() as c:
            return {r.id: {"name": r.name, "email": r.email, "status": r.status} for r in c.execute(select(u.c.id, u.c.name, u.c.email, u.c.status).where(*where))}

    def _graded(self, user_ids: set[str], skill_ids: set[str] | None = None) -> dict[str, list[Evidence]]:
        e = T.skill_evidence
        q = select(e.c.learner_id, e.c.skill_id, e.c.kind, e.c.score, e.c.difficulty, e.c.n_items, e.c.occurred_at, e.c.source_id).where(e.c.learner_id.in_(user_ids))
        if skill_ids is not None:
            q = q.where(e.c.skill_id.in_(skill_ids))
        out: dict[str, list[Evidence]] = defaultdict(list)
        with self.db.begin() as c:
            for r in c.execute(q.order_by(e.c.evidence_id)):
                m = dict(r._mapping)
                learner = m.pop("learner_id")
                ev = Evidence(**m)
                ev.occurred_at = _aware(ev.occurred_at)
                if is_graded(ev):
                    out[learner].append(ev)
        return out

    def _role(self, slug: str):
        role = self.c.careers.get_role(slug)
        if not role:
            raise NotFoundError("unknown career role")
        return role

    def _skill(self, skill_id: str):
        skill = self.c.registry.repo.get(skill_id)
        if not skill:
            raise NotFoundError("skill not found")
        return skill

    def _cohort(self, scope: str, ident: str) -> set[str]:
        with self.db.begin() as c:
            if scope == "role":                       # learners whose current (latest) goal is this role
                g = T.learning_goals
                latest = {r.learner_id: r.role_slug for r in c.execute(select(g.c.learner_id, g.c.role_slug).order_by(g.c.created_at))}
                return {u for u, slug in latest.items() if slug == ident}
            e = T.skill_evidence
            return set(c.execute(select(e.c.learner_id).where(e.c.skill_id == ident).distinct()).scalars())

    # ------------------------------------------------------------------ one learner's figures for one tab
    def _readiness(self, targets, evidence, now) -> tuple[float, float, float]:
        """(readiness, confidence over the assessed requirements, share of requirements assessed)"""
        est = _estimates(evidence, now)
        value, _ = readiness_value(targets, est)
        total = sum(t.importance for t in targets) or 1.0
        assessed = [t for t in targets if t.skill_id in est]
        weight = sum(t.importance for t in assessed)
        conf = sum(t.importance * est[t.skill_id].confidence_score for t in assessed) / weight if weight else 0.0
        return value, round(conf, 3), round(weight / total, 3)

    def _enough(self, scope: str, evidence: list[Evidence], targets, now) -> tuple[float, float, int, str | None]:
        """(value, confidence, assessments, why not ranked)"""
        n = _assessments(evidence)
        if scope == "role":
            value, conf, coverage = self._readiness(targets, evidence, now)
            why = (f"only {round(coverage * 100)}% of the role's requirements assessed" if coverage + EPS < THRESHOLDS["min_role_coverage"]
                   else f"low confidence ({round(conf * 100)}%)" if conf + EPS < THRESHOLDS["min_confidence"] else None)
            return value, conf, n, why
        if not evidence:
            return 0.0, 0.0, 0, "no graded assessments"
        est = estimate(evidence[0].skill_id, evidence, now)
        why = (f"{n} graded assessment{'' if n == 1 else 's'} (needs {THRESHOLDS['min_assessments']})" if n < THRESHOLDS["min_assessments"]
               else f"low confidence ({round(est.confidence_score * 100)}%)" if est.confidence_score + EPS < THRESHOLDS["min_confidence"] else None)
        return est.proficiency_score, est.confidence_score, n, why

    def _improvement(self, scope: str, evidence: list[Evidence], targets, start: datetime, now: datetime) -> dict:
        n = _assessments(evidence)
        if not evidence:
            return {"assessments": 0, "value": None, "why": "no graded assessments"}
        baseline_at = max(start, min(e.occurred_at for e in evidence))
        before = [e for e in evidence if e.occurred_at <= baseline_at]
        latest = max(e.occurred_at for e in evidence)
        if not before or latest <= start or (latest - max(e.occurred_at for e in before)) < timedelta(days=THRESHOLDS["min_improvement_days"]):
            return {"assessments": n, "value": None, "why": f"needs graded assessments {THRESHOLDS['min_improvement_days']} or more days apart in this range"}
        first, confidence, _, _ = self._enough(scope, before, targets, baseline_at)
        last, confidence, _, _ = self._enough(scope, evidence, targets, now)
        return {"assessments": n, "value": round(last - first, 3), "from": round(first, 3), "to": round(last, 3), "confidence": confidence, "why": None}

    def _activity(self, user_ids: set[str], start: datetime) -> dict[str, dict]:
        a, s = T.assessment_attempts, T.content_sessions
        out = {u: {"days": set(), "assessments": 0, "study_sessions": 0} for u in user_ids}
        with self.db.begin() as c:
            for r in c.execute(select(a.c.learner_id, a.c.completed_at, a.c.submitted_at).where(a.c.learner_id.in_(user_ids), a.c.status == "completed")):
                at = _when(r.submitted_at or r.completed_at)
                if at and at >= start:
                    out[r.learner_id]["days"].add(at.date())
                    out[r.learner_id]["assessments"] += 1
            for r in c.execute(select(s.c.user_id, s.c.created_at).where(s.c.user_id.in_(user_ids), s.c.deleted_at.is_(None), s.c.created_at >= start)):
                out[r.user_id]["days"].add(_aware(r.created_at).date())
                out[r.user_id]["study_sessions"] += 1
        return out

    # ------------------------------------------------------------------ ranking
    @staticmethod
    def _rank(rows: list[dict], similar: float) -> list[dict]:
        ranked = sorted((r for r in rows if r["why"] is None), key=lambda r: (-r["value"], -(r.get("confidence") or 0), r["name"].lower()))
        leader, rank = None, 0
        for i, r in enumerate(ranked, 1):
            if leader is None or leader - r["value"] >= similar - EPS:    # compared with the group's best, so ties cannot chain
                leader, rank = r["value"], i
            r["rank"] = rank
        counts: dict[int, int] = defaultdict(int)
        for r in ranked:
            counts[r["rank"]] += 1
        for r in ranked:
            r["similar"] = counts[r["rank"]] > 1
        rest = sorted((r for r in rows if r["why"] is not None), key=lambda r: r["name"].lower())
        for r in rest:
            r.update(rank=None, similar=False)
        return ranked + rest

    def ranking(self, *, scope: str, ident: str, tab: str, days: int = 30, include_disabled: bool = False, now: datetime | None = None) -> dict:
        if scope not in ("role", "skill") or tab not in TABS:
            raise ValidationFailure("unknown scope or tab")
        if (tab == "readiness" and scope != "role") or (tab == "proficiency" and scope != "skill"):
            raise ValidationFailure("readiness compares a career role; proficiency compares a skill")
        now = now or datetime.now(timezone.utc)
        start = now - timedelta(days=days)
        if scope == "role":
            role = self._role(ident)
            targets, title = self.c.careers.targets_for(role), role.title
            skill_ids = {t.skill_id for t in targets}
        else:
            targets, title, skill_ids = [], self._skill(ident).name, {ident}
        cohort = self._cohort(scope, ident)
        users = self._users(cohort, include_disabled)
        evidence = self._graded(set(users), skill_ids)
        activity = self._activity(set(users), start)
        rows = []
        for uid, u in users.items():
            ev, act = evidence.get(uid, []), activity[uid]
            row = {"user_id": uid, "name": u["name"], "email": u["email"], "status": u["status"]}
            if tab == "engagement":
                row.update(value=len(act["days"]), assessments=act["assessments"], study_sessions=act["study_sessions"], why=None)
            elif tab == "improvement":
                row.update(self._improvement(scope, ev, targets, start, now))
            else:
                value, conf, n, why = self._enough(scope, ev, targets, now)
                row.update(value=None if why else value, confidence=conf, assessments=n, why=why)
                if scope == "role":
                    est = _estimates(ev, now)
                    row["critical_gaps"] = sorted(self.c.registry.repo.get(t.skill_id).name for t in targets
                                                  if t.critical and (t.skill_id not in est or est[t.skill_id].proficiency_score < t.target_level))
                else:
                    change = self._improvement(scope, ev, targets, start, now)
                    row["change"] = change["value"]
            rows.append(row)
        similar = 1 if tab == "engagement" else THRESHOLDS["similar_readiness" if scope == "role" else "similar_level"]
        return {"scope": scope, "id": ident, "title": title, "tab": tab, "days": days, "calculated_at": now.isoformat(), "thresholds": THRESHOLDS,
                "learners": len(rows), "items": self._rank(rows, similar)}

    # ------------------------------------------------------------------ side by side
    def compare(self, user_ids: list[str], *, role_slug: str | None = None, days: int = 30, now: datetime | None = None) -> dict:
        ids = list(dict.fromkeys(user_ids))
        if not 2 <= len(ids) <= 4:
            raise ValidationFailure("choose 2 to 4 different learners")
        now = now or datetime.now(timezone.utc)
        start = now - timedelta(days=days)
        users = self._users(set(ids), include_disabled=True)
        if len(users) != len(ids):
            raise NotFoundError("user not found")
        wanted = {t.skill_id for t in self.c.careers.targets_for(self._role(role_slug))} if role_slug else None
        evidence = self._graded(set(ids), wanted)
        names = {s.skill_id: s.name for s in self.c.registry.repo.list(limit=100000)[0]}
        activity = self._activity(set(ids), start)
        skills = sorted(wanted if wanted is not None else {e.skill_id for ev in evidence.values() for e in ev}, key=lambda s: names.get(s, s).lower())
        table, findings, lead = [], [], defaultdict(int)
        for sid in skills:
            cells = {}
            for uid in ids:
                ev = [e for e in evidence.get(uid, []) if e.skill_id == sid]
                if ev:
                    value, conf, n, why = self._enough("skill", ev, [], now)
                    cells[uid] = {"proficiency": value, "confidence": conf, "assessments": n, "enough": why is None,
                                  "change": self._improvement("skill", ev, [], start, now)["value"]}
                else:
                    cells[uid] = None
            name = names.get(sid, sid)
            table.append({"skill_id": sid, "skill": name, "cells": cells})
            solid = sorted(((v["proficiency"], u) for u, v in cells.items() if v and v["enough"]), reverse=True)
            if len(solid) >= 2:
                gap = solid[0][0] - solid[1][0]
                if gap + EPS >= THRESHOLDS["similar_level"]:
                    lead[solid[0][1]] += 1
                    findings.append(f"{users[solid[0][1]]['name']} is {gap:.1f} levels ahead of {users[solid[1][1]]['name']} in {name}.")
                else:
                    findings.append(f"{users[solid[0][1]]['name']} and {users[solid[1][1]]['name']} are similar in {name}.")
            moved = sorted(((v["change"], u) for u, v in cells.items() if v and v["change"] is not None), reverse=True)
            if len(moved) >= 2 and moved[0][0] - moved[1][0] + EPS >= THRESHOLDS["similar_level"]:
                findings.append(f"{users[moved[0][1]]['name']} improved more in {name} ({moved[0][0]:+.1f} against {moved[1][0]:+.1f}).")
        for uid in ids:
            if lead[uid]:
                findings.insert(0, f"{users[uid]['name']} leads in {lead[uid]} skill{'' if lead[uid] == 1 else 's'}.")
        if not findings:
            findings.append("There is not enough graded assessment data to compare these learners yet.")
        learners = [{"user_id": u, "name": users[u]["name"], "status": users[u]["status"], "active_days": len(activity[u]["days"]),
                     "assessments": activity[u]["assessments"], "study_sessions": activity[u]["study_sessions"]} for u in ids]
        return {"learners": learners, "skills": table, "findings": findings, "days": days, "calculated_at": now.isoformat()}
