import pytest

from agent_crew.checks import audit, calculate, show_number
from agent_crew.llm import parse_list, parse_objects


@pytest.mark.parametrize(("text", "result"), [("3 * 1250.5", 3751.5), ("(2 + 3) * -4", -20), ("0.20 * 50", 10)])
def test_sums_are_worked_out_by_code(text, result):
    assert calculate(text) == result


@pytest.mark.parametrize("text", ["__import__('os')", "2 ** 9", "a + 1", "1 / 0", "", "1" * 400, "True + 1", "'a' * 3"])
def test_anything_but_a_plain_sum_is_refused(text):
    with pytest.raises(ValueError):
        calculate(text)


def test_numbers_are_shown_in_the_language():
    assert show_number(1234567.5, "tr") == "1.234.567,5" and show_number(1234567.5, "en") == "1,234,567.5"
    assert show_number(1200, "tr") == "1.200" and show_number(-0.25, "tr") == "-0,25"


@pytest.mark.parametrize("text", ["Toplam 1.250,50 TL [1].", "1250.5 [1]", "1. Adım [1]", "3 kişi [1]", "%32 [1]"])
def test_supported_numbers_pass(text):
    assert audit(text, "1250,50 ve yüzde 32", 1) == []


def test_loose_numbers_and_wrong_sources_are_named():
    problems = audit("Su %45 azaldı [3].", "yüzde 32", 1)
    assert [("45" in p, "3" in p) for p in problems] == [(False, True), (True, False)]
    assert "hiçbiri" in audit("Kaynaksız cümle.", "", 2)[0]


def test_lists_are_found_inside_other_text():
    assert parse_list('Plan: ```json\n["a", "b"]\n```') == ["a", "b"]
    assert parse_objects('{"agent": "quill"}') == [{"agent": "quill"}]
    assert parse_list("no list") == [] and parse_list("[broken") == []


def test_a_very_small_result_is_not_shown_as_zero():
    assert show_number(calculate("1/300"), "en") == "0.0033"
    assert show_number(calculate("-2*0.001"), "tr") == "-0,002"
    assert show_number(0.0, "en") == "0"
