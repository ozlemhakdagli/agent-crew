import json
from pathlib import Path

from conftest import FakeModel

from agent_crew.crew import WORKERS
from agent_crew.evaluate import measure

REQUESTS = Path(__file__).parent.parent / "evaluation" / "requests.json"


def test_only_the_right_agents_and_no_other_count_as_exact(tmp_path):
    model = FakeModel()
    model.plan = [{"agent": "quill", "task": "x"}, {"agent": "almanac", "task": "y"}]
    wanted = (["quill", "almanac"], ["quill"], ["quill", "almanac", "logbook"], ["divider"], [])
    cases = [{"request": "a", "language": "en", "agents": agents} for agents in wanted]
    rows = measure(cases, {}, model, tmp_path)
    assert [row["exact"] for row in rows] == [True, False, False, False, False]
    assert [row["included"] for row in rows] == [True, True, False, False, False]


def test_the_coordinator_knows_the_documents_and_the_language(tmp_path):
    model = FakeModel()
    case = {"request": "a", "language": "en", "agents": []}
    measure([case], {"release-plan.md": "The release is on 9 March."}, model, tmp_path)
    [(system, _)] = model.seen
    assert "release-plan.md" in system and "Write in English" in system


def test_the_requests_are_different_and_name_real_agents():
    cases = json.loads(REQUESTS.read_text(encoding="utf-8"))
    assert len(cases) == len({case["request"] for case in cases}) == 100
    assert all(set(case["agents"]) <= set(WORKERS) and case["language"] in ("tr", "en") for case in cases)


def test_every_agent_is_also_asked_for_in_the_held_out_requests():
    held_out = [case for case in json.loads(REQUESTS.read_text(encoding="utf-8")) if case.get("held_out")]
    assert {agent for case in held_out for agent in case["agents"]} == set(WORKERS)
    assert any(not case["agents"] for case in held_out) and any(len(case["agents"]) > 1 for case in held_out)
