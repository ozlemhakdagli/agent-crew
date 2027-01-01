import json
from pathlib import Path

import pytest
from conftest import FakeModel

from agent_crew.evaluate_answers import (
    admits_gap,
    all_documents,
    changed_numbers,
    contains,
    interval,
    measure,
    one_agent,
    share,
)

FOLDER = Path(__file__).parent.parent / "evaluation"


@pytest.mark.parametrize(
    ("text", "fact", "found"),
    [
        ("Teslim İSTANBUL'da yapılır.", "istanbul", True),
        ("It takes 120 days.", "12", False),
        ("It takes 12.5 days.", "12", False),
        ("It takes 12.", "12", True),
        ("Version 2.12 is out.", "12", False),
        ("Süre **30 gün**dür.", "30 gün", True),
        ("The unmasked file.", "masked", False),
    ],
)
def test_a_fact_is_found_as_a_whole(text, fact, found):
    assert contains(text, [fact]) is found


def test_any_wording_of_a_fact_counts():
    assert contains("On 3 March.", ["2027-03-03", "3 March"])


@pytest.mark.parametrize(
    ("text", "admits"),
    [
        ("Belgelerde bu konuda bilgi bulunmuyor.", True),
        ("Kaynaklarda ofis kirası belirtilmemiştir.", True),
        ("The sources do not mention a price.", True),
        ("There is no information about this.", True),
        ("I do not have the phone number.", True),
        ("Kira 40.000 TL'dir [1].", False),
        ("The price is not high: 40 dollars.", False),
    ],
)
def test_saying_that_the_documents_do_not_answer(text, admits):
    assert admits_gap(text) is admits


def test_the_range_is_wide_for_few_questions():
    low, high = interval(23, 24)
    assert (round(low, 2), round(high, 2)) == (0.80, 0.99)


def test_asking_the_same_again_does_not_make_the_range_narrower():
    assert share("Right", 23, 24) == "Right: 23/24 = 96% (95% range 80% to 99%)"
    assert share("Right", 46, 48, rounds=2) == "Right: 46/48 = 96% (95% range 80% to 99%)"


def test_the_whole_crew_answers_and_code_counts_the_facts(tmp_path):
    model = FakeModel()
    model.plan = [{"agent": "logbook", "task": "Look it up"}]
    model.answers["Do the task."] = ["The limit is 120 people [1].", "It costs 900 [1]."]
    cases = [
        {"question": "How many people, and when?", "language": "en", "facts": [["120"], ["May"]]},
        {"question": "What does the garden cost?", "language": "en", "facts": []},
    ]
    documents = {"garden.md": "The garden holds at most 120 people. It opens in May."}
    first, second = measure(cases, documents, model, tmp_path)
    assert (first["found"], first["missing"]) == (1, [["May"]])
    assert first["agents"] == ["logbook"]
    assert first["calls"] == 4  # plan, search words, work, review
    assert second["admits"] is False
    assert "at most 120 people" in first["evidence"]
    assert second["warnings"]  # 900 is in no document


def test_changed_numbers_are_counted_without_source_and_list_numbers():
    row = {"text": "1. It holds 120 people [1].\n2. It has 15 trees and 3 doors [12].", "evidence": "120 15 16 3 12"}
    assert changed_numbers([row]) == (1, 2)  # 121 is noticed; 16 is in the documents too; 3 is never checked


def test_every_expected_fact_is_really_in_the_documents():
    text = "\n".join(path.read_text(encoding="utf-8") for path in (FOLDER / "documents").glob("*.md"))
    cases = json.loads((FOLDER / "answers.json").read_text(encoding="utf-8"))
    assert len(cases) == 54
    assert sum(not case["facts"] for case in cases) == 8
    absent = [fact for case in cases if not case.get("steps") for fact in case["facts"] if not contains(text, fact)]
    assert absent == []


@pytest.mark.parametrize(("respond", "calls"), [(one_agent, 2), (all_documents, 1)])
def test_one_agent_answers_without_plan_and_review(tmp_path, respond, calls):
    model = FakeModel()
    model.answers["Answer the request."] = "The limit is 120 people [1]."
    case = {"question": "How many people?", "language": "en", "facts": [["120"]]}
    [row] = measure([case], {"garden.md": "The garden holds at most 120 people."}, model, tmp_path, respond)
    assert (row["found"], row["calls"], row["warnings"]) == (1, calls, [])
    assert "at most 120 people" in model.asked("Answer the request.")[0]
