"""The single quiz path: a listed skill or any typed topic, one level scale, one place to create learning content."""
import pytest

from app.core.config import get_settings
from app.core.container import get_container
from app.domains.assessments import analysis
from services import content_generation as cg
from tests.conftest import make_token
from tests.integration.test_assessment_bank_service import fake_json
from tests.integration.test_study_workspace import sse

A, CS = "/api/v1/assessments", "/api/v1/content-sessions"
H = lambda u="learner-1": {"Authorization": f"Bearer {make_token(u)}"}  # noqa: E731


@pytest.fixture
def writer(live_client, monkeypatch):
    """Fake models for new questions and study sections; records the section prompts."""
    prompts = []

    async def questions(prompt):
        n = int(prompt.split("exactly ")[1].split(" ")[0])
        return fake_json(n, base=f"Zig {len(prompts)} {n}", concept="Comptime"), 10, 20

    async def section(sec, prompt):
        from tests.unit.test_content_generation import good_output
        prompts.append((sec.name, prompt))
        return good_output(sec), False

    get_container().bank.call = questions
    monkeypatch.setattr(cg, "_call_model", section)
    return prompts


def wait_until_open(client, aid, headers):
    for _ in range(200):
        d = client.get(f"{A}/{aid}", headers=headers).json()
        if d.get("generation_status") != "generating":
            return d
        client.get(f"{A}/{aid}/events", headers=headers)
    raise AssertionError("questions were never prepared")


def answer(client, aid, headers, right=True):
    out = {}
    for r in get_container().assessments.attempt_questions(aid):
        q = r["question_snapshot"]
        good = q["correct"]
        wrong = [i for i in range(len(q["options"])) if i not in good][:1]
        pick = good if right else wrong
        out[q["question_id"]] = pick if len(good) > 1 else pick[0]
    return client.post(f"{A}/{aid}/submit", json={"answers": out}, headers=headers).json()


def test_a_typed_topic_becomes_a_quiz_that_counts(live_client, writer):
    c, h = live_client, H()
    r = c.post(A, json={"topic": "  Zig   comptime ", "n_questions": 3}, headers=h)
    assert r.status_code == 202, r.text
    aid = r.json()["assessment_id"]
    detail = wait_until_open(c, aid, h)
    assert detail["counted"] is True and len(detail["questions"]) == 3
    skill = get_container().registry.repo.get(detail["skill_id"])
    assert skill.status.value == "proposed"
    result = answer(c, aid, h)
    assert result["counted"] is True and result["score_pct"] == 100.0 and result["proficiency"]["evidence_count"] == 1
    assert [p["skill_id"] for p in c.get("/api/v1/proficiency", headers=h).json()["items"]] == [skill.skill_id]
    # the same words resolve to the same skill the second time
    again = c.post(A, json={"topic": "zig comptime", "n_questions": 3}, headers=h)
    assert again.json()["skill_id"] == skill.skill_id


def test_a_listed_skill_can_be_typed_and_the_request_needs_exactly_one_subject(client):
    h = H()
    typed = client.post(A, json={"topic": "python programming", "n_questions": 3}, headers=h)
    assert typed.status_code == 201 and typed.json()["skill"] == "Python"
    for body in ({"n_questions": 3}, {"skill": "Python", "topic": "SQL", "n_questions": 3}, {"topic": "x", "n_questions": 3}, {"topic": "<script>", "n_questions": 3}):
        assert client.post(A, json=body, headers=h).status_code == 422, body


def test_starting_something_that_needs_the_model_is_limited(live_client, writer, monkeypatch):
    c, h = live_client, H()
    monkeypatch.setattr(get_settings(), "GENERATION_RATE_LIMIT_PER_MINUTE", 1)
    assert c.post(A, json={"topic": "Python", "n_questions": 3}, headers=h).status_code == 201        # stored questions: not limited
    assert c.post(A, json={"topic": "Python", "n_questions": 3}, headers=h).status_code == 201
    assert c.post(A, json={"topic": "Nim macros", "n_questions": 3}, headers=h).status_code == 202
    assert c.post(A, json={"topic": "Crystal fibers", "n_questions": 3}, headers=h).status_code == 429
    assert get_container().registry.resolve("Crystal fibers", 1.0) is None                              # refused before anything is registered


def test_one_level_scale():
    assert [analysis.overall_level(x) for x in (49, 50, 69, 70, 84, 85)] == ["needs_improvement", "developing", "developing", "good", "good", "strong"]
    assert [analysis.content_level(x) for x in (49, 50, 70, 84, 85)] == ["Beginner", "Intermediate", "Intermediate", "Intermediate", "Expert"]


def test_both_kinds_of_content_come_from_one_result(client, monkeypatch):
    prompts = []

    async def section(sec, prompt):
        from tests.unit.test_content_generation import good_output
        prompts.append(prompt)
        return good_output(sec), False
    monkeypatch.setattr(cg, "_call_model", section)
    h = H()
    client.post("/api/v1/goals", json={"role_slug": "ai-engineer", "hours_per_week": 5}, headers=h)
    aid = client.post(A, json={"skill": "Python", "n_questions": 10}, headers=h).json()["assessment_id"]
    assert client.post(f"{A}/{aid}/content", json={"type": "guide"}, headers=h).status_code == 409       # not submitted yet
    answer(client, aid, h, right=False)

    focused = client.post(f"{A}/{aid}/content", json={"type": "focused"}, headers=h).json()
    guide = client.post(f"{A}/{aid}/content", json={"type": "guide"}, headers=h)
    assert guide.status_code == 201, guide.text
    guide = guide.json()
    assert focused["session_id"] != guide["session_id"] and prompts == []                                # creating generates nothing
    assert client.post(f"{A}/{aid}/content", json={"type": "guide"}, headers=h).json()["session_id"] == guide["session_id"]
    assert client.post(f"{A}/{aid}/content", json={"type": "focused"}, headers=h).json()["session_id"] == focused["session_id"]

    s = client.get(f"{CS}/{guide['session_id']}", headers=h).json()
    profile = s["context"]["profile"]
    assert s["learning_level"] == "Beginner" and profile["diagnostic_session_id"] == aid and profile["weak"] and profile["career"]["slug"] == "ai-engineer"
    events = sse(client.post(f"{CS}/{guide['session_id']}/continue", headers=h).text)
    assert events[-1][0] == "done"
    assert any(profile["weak"][0] in p and "AI Engineer" in p for p in prompts)                           # personalised from this quiz

    plan_events = sse(client.post(f"{CS}/{focused['session_id']}/continue", headers=h).text)
    states = [(d["id"], d["status"]) for e, d in plan_events if e == "stage"]
    assert any(i.startswith("section:gap-") and st == "running" for i, st in states) and any(st == "done" for _, st in states)

    assert client.post(f"{A}/{aid}/content", json={"type": "guide"}, headers=H("someone-else")).status_code == 404
    assert client.post(f"{A}/{aid}/content", json={"type": "video"}, headers=h).status_code == 422


def test_knowledge_checks_never_count_even_through_the_quiz_endpoints(client):
    h = H()
    c = get_container()
    skill = c.registry.resolve("Python", 1.0)
    aid, *_ = c.bank.start("learner-1", skill.skill_id, 3, None, "kc-test", kind="knowledge_check", topic="Python", source="question_bank")
    r = answer(client, aid, h)
    assert r["counted"] is False and client.get("/api/v1/proficiency", headers=h).json()["items"] == []
    assert client.get(A, headers=h).json()["total"] == 0
    assert client.post(f"{A}/{aid}/content", json={"type": "guide"}, headers=h).status_code == 404


def _guide(client, h, right):
    aid = client.post(A, json={"skill": "Python", "n_questions": 10}, headers=h).json()["assessment_id"]
    answer(client, aid, h, right=right)
    r = client.post(f"{A}/{aid}/content", json={}, headers=h)                        # the default is the full study guide
    assert r.status_code == 201, r.text
    return aid, r.json(), client.get(f"{CS}/{r.json()['session_id']}", headers=h).json()


def test_each_quiz_gets_its_own_full_guide(client):
    h = H()
    first_quiz, first, guide = _guide(client, h, right=False)
    assert [x["section_key"] for x in guide["sections"]] == cg.SECTION_NAMES and "learning_roadmap" in cg.SECTION_NAMES
    assert client.post(f"{A}/{first_quiz}/content", json={}, headers=h).json() == {**first, "created": False}
    second_quiz, second, newer = _guide(client, h, right=False)                       # same topic, same level, a new result
    assert second["created"] and second["session_id"] != first["session_id"]
    assert newer["context"]["profile"]["diagnostic_session_id"] == second_quiz
    assert client.post(f"{A}/{first_quiz}/content", json={}, headers=h).json()["session_id"] == first["session_id"]   # the older one is still its own
    assert client.get(CS, headers=h).json()["total"] == 2
    other = H("learner-2")
    assert client.post(f"{A}/{first_quiz}/content", json={}, headers=other).status_code == 404


def test_the_roadmap_starts_where_the_quiz_score_puts_the_learner(client, monkeypatch):
    prompts = []

    async def section(sec, prompt):
        from tests.unit.test_content_generation import good_output
        if sec.name == "learning_roadmap":
            prompts.append(prompt)
        return good_output(sec), False
    monkeypatch.setattr(cg, "_call_model", section)
    for user, right, level, start in (("learner-low", False, "Beginner", "foundations"), ("learner-high", True, "Expert", "advanced. Skip the fundamentals")):
        h = H(user)
        _, out, guide = _guide(client, h, right=right)
        assert guide["learning_level"] == level
        sse(client.post(f"{CS}/{out['session_id']}/continue", headers=h).text)
        assert f"Starting point: {start}" in prompts[-1] and f"Learner level: {level}" in prompts[-1]
    from services import prompt_registry as pr
    assert "Do not repeat beginner basics" in pr.build_section_prompt("learning_roadmap", "Python", "Intermediate", 7)
    assert "Starting point" not in pr.build_section_prompt("summary", "Python", "Intermediate", 7)
    assert "learning_roadmap" in pr.CORE_SECTIONS                                      # never postponed by the time budget
