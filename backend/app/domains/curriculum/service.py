"""Personalises a module's study guide from the learner's skill gap. Stored data only, no model call."""
from __future__ import annotations

import hashlib

from app.domains.curriculum.data import Curriculum, Module

WEAK, STRONG = 0.70, 0.85      # quiz accuracy on a module's concepts
DEFAULT_TARGET = 3.0           # when no career role asks for this skill


def concept_accuracy(c, user_id: str, skill_id: str) -> dict[str, float]:
    """The learner's most recent accuracy per concept (history is newest first)."""
    out: dict[str, float] = {}
    for r in c.assessments.concept_history(user_id, skill_id):
        out.setdefault(r["concept"], float(r["accuracy"]))
    return out


def status_of(module: Module, accuracy: dict[str, float]) -> tuple[str, float | None]:
    """``focus`` (answered poorly), ``review`` (answered well), ``standard`` (in between) or ``unassessed``."""
    seen = [accuracy[k] for k in module.concepts if k in accuracy]
    if not seen:
        return "unassessed", None
    a = sum(seen) / len(seen)
    return ("focus" if a < WEAK else "review" if a >= STRONG else "standard"), round(a, 2)


def skill_gap(c, user_id: str, cur: Curriculum) -> dict:
    """Current level, target level and the career role that sets the target."""
    skill = c.registry.resolve(cur.skill_slug, 1.0)
    out = {"skill_id": skill.skill_id if skill else None, "current": 0.0, "target": DEFAULT_TARGET, "assessed": False, "role": None}
    if not skill:
        return out
    goals = c.store.list_goals(user_id)
    role = c.careers.get_role(goals[-1]["role_slug"]) if goals else None
    node = c.explorer.evaluate(user_id, role).nodes.get(skill.skill_id) if role else None
    if node:
        out["role"] = role.title
    else:
        node = c.explorer.evaluate(user_id, None).nodes[skill.skill_id]
    out.update(current=round(node.proficiency, 1), target=round(node.target, 1) if out["role"] else DEFAULT_TARGET, assessed=node.evidence_count > 0)
    return out


def level_for(gap: dict) -> tuple[str, int]:
    """(guide level, 0-10 score) from the measured proficiency; an unassessed learner starts as a beginner."""
    cur = gap["current"] if gap["assessed"] else 0.0
    return ("Beginner" if cur < 1.5 else "Intermediate" if cur < 3.5 else "Expert"), min(10, max(0, round(cur * 2)))


def _prompt(cur: Curriculum, m: Module, gap: dict, status: str, accuracy: float | None) -> str:
    i = cur.modules.index(m)
    lines = [f"This guide is module {i + 1} of {len(cur.modules)} in the {cur.skill_name} course: {m.title}. Cover: {'; '.join(m.topics)}.",
             "Keep every section, including the roadmap and recommendations, inside this module."]
    if i:
        lines.append(f"Earlier modules already teach: {', '.join(x.title for x in cur.modules[:i])}. Do not re-teach them.")
    if i + 1 < len(cur.modules):
        lines.append(f"Later modules cover: {', '.join(x.title for x in cur.modules[i + 1:])}. Mention them only briefly.")
    if gap["assessed"]:
        need = f" required for {gap['role']}" if gap["role"] else ""
        lines.append(f"Skill gap: the learner is at {gap['current']:.1f} of 5 in {cur.skill_name}; the target{need} is {gap['target']:.1f}.")
    else:
        lines.append(f"The learner's {cur.skill_name} level has not been assessed: assume no earlier knowledge of this module.")
    if status == "focus":
        lines.append(f"They scored {accuracy:.0%} on questions about this module. This is a gap: explain from first principles, add worked examples "
                     "and common mistakes, and end with practice.")
    elif status == "review":
        lines.append(f"They scored {accuracy:.0%} on questions about this module. Summarise the basics briefly and concentrate on advanced points.")
    return "\n" + "\n".join(lines)


def apply(c, user_id: str, topic: str, profile: dict | None) -> dict | None:
    """``profile`` with the module and skill-gap instructions added; unchanged for a topic that is not a module."""
    found = c.courses.for_topic(topic)
    if not found:
        return profile
    cur, m = found
    gap = skill_gap(c, user_id, cur)
    status, accuracy = status_of(m, concept_accuracy(c, user_id, gap["skill_id"]) if gap["skill_id"] else {})
    text = _prompt(cur, m, gap, status, accuracy)
    base = profile or {"career": None, "level": level_for(gap)[0], "weak": [], "strong": [], "diagnostic_session_id": None}
    return {**base, "module": {"skill": cur.skill_slug, "key": m.key, "status": status, "accuracy": accuracy, "current": gap["current"], "target": gap["target"],
                               "prompt": text, "digest": hashlib.sha256(f"{cur.version}|{text}".encode()).hexdigest()[:10]}}
