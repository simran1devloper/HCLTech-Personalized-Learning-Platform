"""Course modules: the SAP HANA sequence, content written for the learner's skill gap, and module-based progress."""
from collections import Counter

from app.core.container import get_container
from app.domains.assessments.bank.seed_data import SEED
from app.domains.curriculum import service
from app.domains.curriculum.data import CURRICULA, SAP_HANA
from tests.conftest import make_token
from tests.integration.test_content_endpoints import sse
from tests.integration.test_study_workspace import model  # noqa: F401 - fixture

M = "/api/v1/skills/sap-hana/modules"
CS = "/api/v1/content-sessions"
H = lambda u="learner-1": {"Authorization": f"Bearer {make_token(u)}"}  # noqa: E731


def test_every_module_is_measured_by_the_question_bank():
    assert len(CURRICULA) == 17
    for cur in CURRICULA.values():
        per = Counter(q["concept"] for q in SEED[cur.skill_name])
        assert {k for m in cur.modules for k in m.concepts} == set(per), cur.skill_name
        assert all(sum(per[k] for k in m.concepts) >= 5 for m in cur.modules), cur.skill_name      # enough for a full quiz


def test_quiz_accuracy_decides_the_module_status():
    m = SAP_HANA.modules[0]
    assert [service.status_of(m, a)[0] for a in ({}, {"Fundamentals": 0.5}, {"Fundamentals": 0.75}, {"Fundamentals": 1.0})] == ["unassessed", "focus", "standard", "review"]


def test_modules_are_listed_in_order_and_open_one_session_each(client, model):  # noqa: F811
    d = client.get(M, headers=H()).json()
    assert [x["key"] for x in d["modules"]] == ["fundamentals", "architecture", "database", "sql", "sqlscript", "modelling"]
    assert d["recommended_module"] == "fundamentals" and not d["assessed"]
    first = client.post(f"{M}/sqlscript/session", headers=H())
    again = client.post(f"{M}/sqlscript/session", headers=H())
    assert first.status_code == 201 and again.status_code == 200 and first.json()["id"] == again.json()["id"]
    assert first.json()["topic"] == "SAP HANA: SQLScript" and first.json()["learning_level"] == "Beginner"
    assert client.get("/api/v1/skills/python/modules", headers=H()).json()["modules"] == []
    assert client.post(f"{M}/nope/session", headers=H()).status_code == 404


def test_the_guide_is_written_for_the_module_and_the_gap(client, model, monkeypatch):  # noqa: F811
    client.post("/api/v1/goals", json={"role_slug": "sap-basis-consultant", "hours_per_week": 5}, headers=H())
    monkeypatch.setattr(service, "concept_accuracy", lambda c, u, s: {"SQLScript": 0.5} if u == "learner-1" else {"SQLScript": 1.0})
    prompts = {}
    for user in ("learner-1", "learner-2"):
        sid = client.post(f"{M}/sqlscript/session", headers=H(user)).json()["id"]
        assert client.post(f"{CS}/{sid}/continue", headers=H(user)).status_code == 200
        prompts[user] = model.prompts["deep_dive"]
        model.prompts.clear()
    weak, strong = prompts["learner-1"], prompts["learner-2"]
    assert "module 5 of 6" in weak and "table variables" in weak and "Do not re-teach" in weak and "Later modules cover: Modelling" in weak
    assert "scored 50%" in weak and "This is a gap" in weak and "Depth for this section: deep" in weak
    assert "concentrate on advanced points" in strong and "This is a gap" not in strong       # a different gap is never served the first learner's copy


def test_module_progress_counts_towards_the_skill(client, model):  # noqa: F811
    sid = client.post(f"{M}/fundamentals/session", headers=H()).json()["id"]
    sse(client.post(f"{CS}/{sid}/continue", headers=H()).text)
    d = client.get(M, headers=H()).json()
    assert not d["modules"][0]["completed"] and d["recommended_module"] == "fundamentals"      # read, but the quiz is not passed yet
    assert take_quiz(client, sid)["passed"]
    d = client.get(M, headers=H()).json()
    assert d["modules"][0]["completed"] and d["recommended_module"] == "architecture"
    c = get_container()
    skill = c.registry.resolve("sap-hana", 1.0)
    assert round(c.explorer.evaluate("learner-1", None).nodes[skill.skill_id].learning_progress, 2) == round(1 / 6, 2)


def test_a_session_knows_its_module_and_the_next_one(client, model):  # noqa: F811
    sid = client.post(f"{M}/sql/session", headers=H()).json()["id"]
    m = client.get(f"{CS}/{sid}/module", headers=H()).json()["module"]
    assert (m["position"], m["total"], m["next"]["key"]) == (4, 6, "sqlscript")
    last = client.post(f"{M}/modelling/session", headers=H()).json()["id"]
    assert client.get(f"{CS}/{last}/module", headers=H()).json()["module"]["next"] is None
    other = client.post(CS, json={"topic": "Docker"}, headers=H()).json()["id"]
    assert client.get(f"{CS}/{other}/module", headers=H()).json() == {"module": None}
    assert client.get(f"{CS}/{sid}/module", headers=H("intruder")).status_code == 404


def take_quiz(client, sid, user="learner-1", right=True):
    q = client.post(f"{CS}/{sid}/module-quiz", headers=H(user)).json()
    key = {r["question_snapshot"]["question_id"]: r["question_snapshot"]["correct"][0] for r in get_container().assessments.attempt_questions(q["quiz_id"])}
    answers = {k: v if right else (v + 1) % 4 for k, v in key.items()}
    return client.post(f"/api/v1/module-quizzes/{q['quiz_id']}/submit", json={"answers": answers}, headers=H(user)).json()


def test_the_module_quiz_hides_answers_grades_and_sets_the_gap(client, model):  # noqa: F811
    sid = client.post(f"{M}/sql/session", headers=H()).json()["id"]
    q = client.post(f"{CS}/{sid}/module-quiz", headers=H()).json()
    assert len(q["questions"]) == 5 and all("correct" not in x and "explanation" not in x and x["objective"] == "SQL" for x in q["questions"])
    assert client.post(f"{CS}/{sid}/module-quiz", headers=H()).json()["quiz_id"] == q["quiz_id"]          # an open quiz is resumed
    assert client.post(f"/api/v1/module-quizzes/{q['quiz_id']}/submit", json={"answers": {}}, headers=H("intruder")).status_code == 404
    bad = take_quiz(client, sid, right=False)
    assert bad["score"] == 0 and not bad["passed"]
    assert client.get(M, headers=H()).json()["modules"][3]["gap_status"] == "focus"
    good = take_quiz(client, sid)
    assert good["passed"] and client.get(M, headers=H()).json()["modules"][3]["gap_status"] == "review"    # the latest result counts
    c = get_container()
    assert not c.store.evidence_for("learner-1")                                                          # never proficiency evidence


def test_only_a_module_session_has_a_module_quiz(client, model):  # noqa: F811
    other = client.post(CS, json={"topic": "Docker"}, headers=H()).json()["id"]
    assert client.post(f"{CS}/{other}/module-quiz", headers=H()).status_code == 404


def test_staff_edit_a_course_and_learners_keep_their_work(client, model, account):  # noqa: F811
    staff = account("Admin A", "admin").headers
    A = "/api/v1/admin/courses"
    assert len(client.get(A, headers=staff).json()["items"]) == 17 and client.get(A, headers=H()).status_code == 403
    sid = client.post(f"{M}/sql/session", headers=H()).json()["id"]
    assert take_quiz(client, sid)["passed"]
    mods = next(x for x in client.get(A, headers=staff).json()["items"] if x["skill_slug"] == "sap-hana")["modules"]
    body = [{k: m[k] for k in ("key", "title", "topics", "concepts")} for m in mods]
    body[3]["title"] = "HANA SQL"
    body.append({"title": "Security", "topics": ["users and roles"], "concepts": []})
    saved = client.put(f"{A}/sap-hana", json={"modules": body}, headers=staff)
    assert saved.status_code == 200 and saved.json()["customised"] and len(saved.json()["modules"]) == 7, saved.text
    d = client.get(M, headers=H()).json()["modules"]
    assert d[3]["title"] == "HANA SQL" and d[3]["session_id"] == sid and d[3]["quiz_passed"]                   # the rename kept the learner's work
    new = client.post(f"{M}/security/session", headers=H()).json()["id"]
    assert client.get(f"{CS}/{new}/module", headers=H()).json()["module"]["has_quiz"] is False
    assert client.put(f"{A}/sap-hana", json={"modules": [{**body[0], "concepts": ["Nope"]}]}, headers=staff).status_code == 422
    assert client.put(f"{A}/sap-hana", json={"modules": [body[0], {**body[1], "title": "Fundamentals"}]}, headers=staff).status_code == 422
    assert client.delete(f"{A}/sap-hana", headers=staff).json() == {"result": "reset"}
    assert len(client.get(M, headers=H()).json()["modules"]) == 6
    assert client.put(f"{A}/python", json={"modules": [{"title": "Basics", "topics": ["syntax"], "concepts": []}]}, headers=staff).status_code == 200
    assert client.delete(f"{A}/python", headers=staff).json() == {"result": "deleted"}
