"""Roadmap progress and automatic re-planning, derived only from stored records (quiz attempts, study-guide reading state, proficiency
evidence, tutor conversations). Nothing here accepts a completion claim from the client and no model is called."""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.core.container import Container
from app.domains.learning_intelligence.proficiency import Evidence, estimate
from app.domains.roadmap_engine.engine import RoadmapConfig, _finalize, _hours, generate, recompile
from app.domains.roadmap_engine.models import ItemStatus, Roadmap, RoadmapDiff
from app.domains.skill_intelligence.mastery import SkillStatus
from app.domains.skill_registry.normalize import slugify

log = logging.getLogger(__name__)

PASS_SCORE = 0.7                       # a quiz counts as passed from this score
CONTENT_WEIGHT, QUIZ_WEIGHT, LEVEL_WEIGHT = 30, 30, 40
CFG = RoadmapConfig(min_confidence_to_skip=0.5)   # a skill leaves the plan only at the same confidence a milestone needs to complete
DONE = (ItemStatus.COMPLETED, ItemStatus.SKIPPED_MASTERED)


@dataclass
class _Reads:
    """What one request needs about a learner, each read once."""
    evidence: list[Evidence]
    topics: list[dict]
    attempts: list
    roadmaps: list[Roadmap]


def _read(c: Container, user: str) -> _Reads:
    return _Reads(c.store.evidence_for(user), c.history.topic_progress(user), c.store.list_attempts(user, 1000)[0], c.store.list_roadmaps(user))


def _evaluate(c: Container, user: str, role, reads: _Reads, now: datetime | None = None):
    return c.explorer.evaluate(user, role, now, evidence=reads.evidence, topics=reads.topics)


def _targets(c: Container, role) -> list:
    """The role's skill targets from the explorer's cache. ``careers.targets_for`` queries the database several times per skill,
    which made saving a goal take many seconds on a remote database."""
    return c.explorer.scope_for(c.explorer.static(), role)[1]


def _planning_estimates(reads: _Reads, nodes: dict) -> dict:
    """Self-submitted evidence can raise a level but never drops a skill from the plan: only graded mastery may do that."""
    graded = {a.skill_id for a in reads.attempts if a.status == "completed" and a.results}
    now = datetime.now(timezone.utc)
    out = {}
    for sid in {x.skill_id for x in reads.evidence}:
        e = estimate(sid, reads.evidence, now)
        trusted = sid in graded or (sid in nodes and nodes[sid].status == SkillStatus.MASTERED)
        out[sid] = e if trusted else e.model_copy(update={"confidence_score": min(e.confidence_score, CFG.min_confidence_to_skip - 0.01)})
    return out


def _mastered(node, target: float) -> bool:
    return bool(node) and node.status == SkillStatus.MASTERED and node.proficiency >= target


def _align_targets(rm: Roadmap, nodes: dict, skills: dict) -> list[str]:
    """Give every open milestone the same target level the skill checklist shows. The engine assumes a fixed level for a skill that is
    only a prerequisite, while the explorer asks for what the skills depending on it need. Returns the names that changed."""
    changed = []
    for m in rm.milestones:
        node = nodes.get(m.skill_id)
        if not node or m.status in (*DONE, ItemStatus.SUPERSEDED) or round(node.target, 2) == m.target_level:
            continue
        old, m.target_level = m.target_level, round(node.target, 2)
        m.estimated_hours = _hours(skills[m.skill_id], m.from_level, m.target_level, CFG)
        m.completion_criteria = {**m.completion_criteria, "min_proficiency": m.target_level}
        m.objectives = [o.replace(f"proficiency {old:.1f}/5", f"proficiency {m.target_level:.1f}/5") for o in m.objectives]
        changed.append(m.skill_name)
    return changed


# ---------------------------------------------------------------------------------------------- re-planning
def replan(c: Container, user: str, rm: Roadmap, *, reason: str, hours_per_week: float | None = None, save: bool = True,
           reads: _Reads | None = None, nodes: dict | None = None) -> tuple[Roadmap, RoadmapDiff]:
    """Complete the milestones the evidence now supports and re-plan the rest. A new version is stored only if something changed.
    Every re-plan, automatic or requested by the learner, goes through here."""
    role = c.careers.get_role(rm.goal)
    if not role:
        return rm, RoadmapDiff()
    reads = reads or _read(c, user)
    nodes = nodes if nodes is not None else _evaluate(c, user, role, reads).nodes
    st = c.explorer.static()
    work = rm.model_copy(deep=True)
    now = datetime.now(timezone.utc)
    # skills the career no longer asks for (staff edited it, or the skill was retired) leave the plan; finished work stays
    dropped = []
    for m in work.milestones:
        if m.status != ItemStatus.SUPERSEDED and (m.skill_id not in st.skills or (m.status not in DONE and m.skill_id not in nodes)):
            m.status = ItemStatus.SUPERSEDED
            dropped.append(m.skill_name)
    retargeted = _align_targets(work, nodes, st.skills)
    completed = []
    for m in work.milestones:
        if m.status not in (*DONE, ItemStatus.SUPERSEDED) and _mastered(nodes.get(m.skill_id), m.target_level):
            m.status, m.completed_at = ItemStatus.COMPLETED, now
            completed.append(m.skill_name)
    new, diff = recompile(work, _targets(c, role), _planning_estimates(reads, nodes), st.skills, st.graph, cfg=CFG)
    _align_targets(new, nodes, st.skills)       # skills the re-plan has just added
    diff.removed = [*dropped, *diff.removed]
    hours_changed = hours_per_week is not None and hours_per_week != rm.hours_per_week
    if not (completed or retargeted or dropped or diff.changed or hours_changed):
        return rm, diff
    summary = [f"completed: {', '.join(completed)}"] if completed else []
    if retargeted:
        summary.append(f"target level updated: {', '.join(retargeted)}")
    if diff.changed:
        summary += new.change_summary if new.version != rm.version else [f"removed: {', '.join(dropped)}"]
    if hours_changed:
        summary.append(f"weekly hours changed from {rm.hours_per_week:g} to {hours_per_week:g}")
        new.hours_per_week = hours_per_week
    new.version, new.created_at = rm.version + 1, now
    new.change_summary = [f"{reason}: {s}" for s in summary]
    _finalize(new)
    if save:
        c.store.save_roadmap(new)
    diff.skipped = [*completed, *diff.skipped]
    return new, diff


def sync_roadmap(c: Container, user: str, rm: Roadmap, *, reason: str, hours_per_week: float | None = None) -> Roadmap:
    return replan(c, user, rm, reason=reason, hours_per_week=hours_per_week)[0]


def roadmap_for(c: Container, user: str, role_slug: str) -> Roadmap | None:
    return next((r for r in c.store.list_roadmaps(user) if r.goal == role_slug), None)


def ensure_roadmap(c: Container, user: str, role_slug: str, hours_per_week: float) -> Roadmap:
    """The roadmap for a newly saved goal: generated the first time, brought up to date when the learner returns to a career."""
    existing = roadmap_for(c, user, role_slug)
    if existing:
        return sync_roadmap(c, user, existing, reason="Career goal updated", hours_per_week=hours_per_week)
    role = c.careers.get_role(role_slug)
    reads = _read(c, user)
    rm = _new_roadmap(c, user, role, hours_per_week, reads, _evaluate(c, user, role, reads).nodes)
    c.store.save_roadmap(rm)
    return rm


def _new_roadmap(c: Container, user: str, role, hours_per_week: float, reads: _Reads, nodes: dict) -> Roadmap:
    st = c.explorer.static()
    rm = generate(user, role.slug, _targets(c, role), _planning_estimates(reads, nodes), st.skills, st.graph,
                  hours_per_week=hours_per_week, cfg=CFG)
    _align_targets(rm, nodes, st.skills)
    _finalize(rm)
    rm.change_summary = [f"Created for your {role.title} goal from your current skill levels"]
    return rm


def live_roadmap(c: Container, user: str, role) -> dict:
    """The roadmap for any career, computed now from the current catalogue and the learner's records, the way the Skill Explorer works.
    Writes nothing: ``stale`` tells the caller that the stored plan for the current goal is missing or behind."""
    with c.store.db.reading():
        reads = _read(c, user)
        goals = c.store.list_goals(user)
        goal = goals[-1] if goals else None
        is_goal = bool(goal) and goal["role_slug"] == role.slug
        stored = next((r for r in reads.roadmaps if r.goal == role.slug), None)
        hours = goal["hours_per_week"] if goal else 5.0
        ev = _evaluate(c, user, role, reads)
        if stored:
            rm, _ = replan(c, user, stored, reason="Updated", hours_per_week=hours if is_goal else None, save=False, reads=reads, nodes=ev.nodes)
        else:
            rm = _new_roadmap(c, user, role, hours, reads, ev.nodes)
            for m in rm.milestones:
                m.item_id = m.skill_id          # nothing is stored, so keep ids stable between requests
        out = build_progress(c, user, rm, reads=reads, ev=ev)
    stale = stored is None or rm.version != stored.version
    return {**out, "roadmap_id": stored.roadmap_id if stored else None, "version": stored.version if stored else None,
            "is_goal": is_goal, "stale": stale, "skills": [n.model_dump(mode="json") for n in ev.nodes.values()]}


def sync_current(c: Container, user: str, *, reason: str) -> None:
    """Best effort after new evidence: a planning problem must never fail the request that recorded the evidence."""
    try:
        goals = c.store.list_goals(user)
        if goals and (rm := roadmap_for(c, user, goals[-1]["role_slug"])):
            sync_roadmap(c, user, rm, reason=reason)
    except Exception:  # noqa: BLE001
        log.exception("roadmap sync failed")


# ---------------------------------------------------------------------------------------------- progress view
def _why(sid: str, nodes: dict, graph) -> str | None:
    """Why this skill is on the plan, in a sentence a learner can read."""
    node = nodes.get(sid)
    if not node:
        return None
    first = "This career needs it, and it is essential." if node.is_target and node.critical else \
        "This career needs it." if node.is_target else "The career does not ask for it directly, but other skills build on it."
    later = sorted(nodes[d].name for d in graph.direct_dependents(sid) if d in nodes and nodes[d].status != SkillStatus.MASTERED)
    if not later:
        return first
    named = later[:3] if len(later) <= 3 else [*later[:2], f"{len(later) - 2} more"]
    return f"{first} You need it before {', '.join(named[:-1]) + ' and ' if len(named) > 1 else ''}{named[-1]}."


def _remaining(node, target: float) -> str:
    """In plain words, what still has to happen before an open milestone completes."""
    level, confidence = (node.proficiency, node.confidence) if node else (0.0, 0.0)
    if level < target:
        return f"Score well on a quiz to raise your level from {level:.1f} to {target:.1f}."
    if node.status == SkillStatus.NEEDS_REVISION:
        return "Take a new quiz to refresh this skill."
    # prof-v1: confidence = 1 - exp(-weight / 2) for consistent results, and one quiz of 5+ questions adds a weight of 1
    have = -2 * math.log(max(1e-6, 1 - min(confidence, CFG.min_confidence_to_skip)))
    n = max(1, math.ceil(-2 * math.log(1 - CFG.min_confidence_to_skip) - have))
    return f"Level reached. Score well on {n} more quiz{'zes' if n > 1 else ''} (5 or more questions) to complete it."


def _quizzes(attempts: list) -> dict[str, list[dict]]:
    """Counted quiz results per skill, newest first."""
    out: dict[str, list[dict]] = {}
    for a in attempts:
        if a.status == "completed" and a.results:
            out.setdefault(a.skill_id, []).append({"assessment_id": a.attempt_id, "score": round(sum(r["earned"] for r in a.results) / len(a.results), 3),
                                                   "at": (a.completed_at or a.started_at).isoformat()})
    for items in out.values():
        items.sort(key=lambda x: x["at"], reverse=True)
    return out


def _content(c: Container, user: str, wanted: set[str], topics: list[dict]) -> dict[str, dict]:
    """Per skill, the study guide the learner has got furthest through (sections they marked understood)."""
    index = c.explorer.static().topic_index
    out: dict[str, dict] = {}
    for row in topics:                                  # newest first, so ties go to the most recent guide
        sid = index.get(row["normalized_topic"]) or index.get(slugify(row["normalized_topic"]))
        if sid not in wanted or not row["total_sections"]:
            continue
        states = c.history.get_states(user, row["id"]) or {}
        marks = [s["updated_at"] for s in states.values() if s["understood"]]
        total = row["total_sections"]
        done = min(len(marks), total)
        if sid not in out or done / total > out[sid]["done_sections"] / out[sid]["total_sections"]:
            out[sid] = {"session_id": row["id"], "done_sections": done, "total_sections": total, "completed": done == total,
                        "completed_at": max(marks).isoformat() if done == total else None}
    return out


def build_progress(c: Container, user: str, rm: Roadmap, now: datetime | None = None, *, reads: _Reads | None = None, ev=None) -> dict:
    now = now or datetime.now(timezone.utc)
    role = c.careers.get_role(rm.goal)
    reads = reads or _read(c, user)
    ev = ev or _evaluate(c, user, role, reads, now)
    st = c.explorer.static()
    rm = rm.model_copy(deep=True)
    _align_targets(rm, ev.nodes, st.skills)     # plans saved before targets were aligned
    live = sorted((m for m in rm.milestones if m.status != ItemStatus.SUPERSEDED), key=lambda m: m.order)
    quizzes, content = _quizzes(reads.attempts), _content(c, user, {m.skill_id for m in live}, reads.topics)
    chats: dict[str, int] = {}
    for conv in c.tutor.list_conversations(user):
        if conv.get("skill_id"):
            chats[conv["skill_id"]] = chats.get(conv["skill_id"], 0) + 1

    items = []
    for m in live:
        node = ev.nodes.get(m.skill_id)
        level, confidence = (node.proficiency, node.confidence) if node else (0.0, 0.0)
        history = quizzes.get(m.skill_id, [])
        best = max((q["score"] for q in history), default=None)
        passed = best is not None and best >= PASS_SCORE
        guide = content.get(m.skill_id)
        done = m.status in DONE or _mastered(node, m.target_level)
        # a learner whose level already meets the target is not held back by prerequisites: they only need to confirm it
        missing = [] if done or not node or level >= m.target_level else node.missing_prerequisites
        locked_by = []
        if missing:
            direct = set(st.graph.direct_prerequisites(m.skill_id))
            for p in [p for p in missing if p in direct] or missing:
                locked_by.append({"skill_id": p, "name": st.skills[p].name, "required_level": st.min_levels.get((m.skill_id, p), c.explorer.mastery_cfg.default_target),
                                  "current_level": round(ev.nodes[p].proficiency, 2) if p in ev.nodes else 0.0})
        started = bool(history) or bool(guide and guide["done_sections"]) or level > 0 or m.status == ItemStatus.IN_PROGRESS
        status = "completed" if done else "locked" if locked_by else "in_progress" if started else "up_next"
        if done:
            percent = 100
        else:
            read = guide["done_sections"] / guide["total_sections"] if guide else 0.0
            toward = min(1.0, level / m.target_level) * min(1.0, confidence / CFG.min_confidence_to_skip) if m.target_level else 0.0
            percent = min(99, round(CONTENT_WEIGHT * read + QUIZ_WEIGHT * passed + LEVEL_WEIGHT * toward))
        items.append({
            "item_id": m.item_id, "skill_id": m.skill_id, "skill_name": m.skill_name, "order": m.order, "kind": m.kind, "status": status, "progress": percent,
            "current_level": round(level, 2), "target_level": m.target_level, "confidence": round(confidence, 2), "required_confidence": CFG.min_confidence_to_skip,
            "level_reached": level >= m.target_level, "estimated_hours": m.estimated_hours, "objectives": m.objectives,
            "description": st.skills[m.skill_id].description if m.skill_id in st.skills else "", "why": _why(m.skill_id, ev.nodes, st.graph) if role else None,
            "remaining": None if done or locked_by else _remaining(node, m.target_level),
            "locked_by": locked_by, "completed_at": m.completed_at.isoformat() if m.completed_at else None,
            "content": guide,
            "quiz": {"attempts": len(history), "passed": passed, "pass_score": PASS_SCORE, "best_score": best,
                     "latest_score": history[0]["score"] if history else None, "history": history[:5]},
            "tutor_chats": chats.get(m.skill_id, 0),
        })

    total_hours = sum(i["estimated_hours"] for i in items)
    done_hours = sum(i["estimated_hours"] for i in items if i["status"] == "completed")
    remaining = total_hours - done_hours
    count = {k: sum(i["status"] == k for i in items) for k in ("completed", "in_progress", "up_next", "locked")}
    percent = round(sum(i["progress"] * i["estimated_hours"] for i in items) / total_hours) if total_hours else 100   # weighted by effort
    finish = (now + timedelta(days=math.ceil(7 * remaining / rm.hours_per_week))).date().isoformat() if remaining else None
    # finish what was started (the furthest along first) before suggesting something new
    started = [i for i in items if i["status"] == "in_progress"]
    best = max(started, key=lambda i: (i["progress"], -i["order"])) if started else next((i for i in items if i["status"] == "up_next"), None)
    nxt = best["item_id"] if best else None

    # Skills already proven that this career does not ask for: kept visible as achievements, not part of the active path.
    scope = set(ev.nodes)
    proven = {sid: n for sid, n in _evaluate(c, user, None, reads, now).nodes.items() if n.status == SkillStatus.MASTERED}
    earned = {sid: {"skill_id": sid, "name": n.name, "level": round(n.proficiency, 2)} for sid, n in proven.items() if sid not in scope}
    for other in reads.roadmaps:
        for m in other.milestones:
            if m.status == ItemStatus.COMPLETED and m.skill_id not in scope:
                earned.setdefault(m.skill_id, {"skill_id": m.skill_id, "name": m.skill_name, "level": m.target_level})

    return {"roadmap_id": rm.roadmap_id, "version": rm.version, "goal": rm.goal, "goal_title": role.title if role else rm.goal,
            "hours_per_week": rm.hours_per_week, "updated_at": rm.created_at.isoformat(), "change_summary": rm.change_summary,
            "summary": {**count, "total": len(items), "percent": percent, "total_hours": round(total_hours, 1), "completed_hours": round(done_hours, 1),
                        "remaining_hours": round(remaining, 1), "estimated_completion": finish},
            "next_item_id": nxt, "milestones": items, "achievements": sorted(earned.values(), key=lambda a: a["name"])}
