import pytest

from agent_crew.checks import audit, calculate, loose_inputs, plain_thousands, show_number, unsupported
from agent_crew.llm import parse_list, parse_objects


@pytest.mark.parametrize(("text", "result"), [("3 * 1250.5", 3751.5), ("(2 + 3) * -4", -20), ("0.20 * 50", 10)])
def test_sums_are_worked_out_by_code(text, result):
    assert calculate(text) == result


@pytest.mark.parametrize("text", ["__import__('os')", "2 ** 9", "a + 1", "1 / 0", "", "1" * 400, "True + 1", "'a' * 3"])
def test_anything_but_a_plain_sum_is_refused(text):
    with pytest.raises(ValueError):
        calculate(text)


@pytest.mark.parametrize(
    ("text", "days"),
    [
        ("2026-12-24 - 2026-11-30", 24),
        ("2026-11-30 - 2026-12-24", -24),
        ("'2028-03-01' - '2028-02-28'", 2),  # a leap year
        ("(2026-12-24 - 2026-12-10) / 7", 2),
    ],
)
def test_days_between_dates_are_counted_by_code(text, days):
    assert calculate(text) == days


@pytest.mark.parametrize("text", ["2026-10-12", "2026-12-24 + 2026-11-30", "2026-12-24 * 2", "2026-02-30 - 2026-02-01"])
def test_dates_can_only_be_subtracted(text):
    with pytest.raises(ValueError):
        calculate(text)


@pytest.mark.parametrize(
    ("expression", "text", "language", "plain"),
    [
        ("1.850 * 12", "Aylık 1.850 TL", "tr", "1850 * 12"),
        ("43.275 * 40", "Litresi 43,275 TL", "tr", "43.275 * 40"),  # the model turned the comma into a point
        ("1.850 * 2", "11.850 TL ve 1.850.000 TL", "tr", "1.850 * 2"),
        ("2 / 0.125", "0.125", "tr", "2 / 0.125"),
        ("8 * 1.125", "1.125 m long", "en", "8 * 1.125"),
        ("1.250.000 * 0.03", "1.250.000 TL", "en", "1250000 * 0.03"),  # two points are never decimals
    ],
)
def test_thousands_copied_from_a_turkish_text_are_no_decimals(expression, text, language, plain):
    assert plain_thousands(expression, text, language) == plain


@pytest.mark.parametrize(
    ("expression", "evidence", "loose"),
    [
        ("850000 * 0.20", "850.000 TL'nin yüzde 20'si", []),
        ("850000 * 0.05", "850.000 TL'nin yüzde beşi", []),  # single digits are not checked
        ("2 / 0.125", "0,125 litre", []),
        ("236.50 * 1.10", "236.50 with a 10% tip", []),
        ("12400 * 0.82", "12.400 TL, yüzde 18 indirim", []),
        ("12400 * 0.82", "12.400 TL", ["0.82"]),
        ("12400 * 0.12", "12.400 TL", ["0.12"]),  # 12 months are no 12 percent
        ("240 * 1.07", "240 people", ["1.07"]),
        ("1850 * 12", "1.850 TL", []),
        ("30 / 240 * 100", "30 of 240", []),
        ("100 / 4", "4 people", ["100"]),
        ("2 * 5000", "2 tents", ["5000"]),
    ],
)
def test_inputs_of_a_sum_that_nobody_gave_are_found(expression, evidence, loose):
    assert loose_inputs(expression, evidence) == loose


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


def test_a_made_up_date_is_named_once():
    assert unsupported("2027-10-12", "") == ["2027-10-12"]
    assert unsupported("2026-02-05", "5 February 2027") == ["2026"]


def test_lists_are_found_inside_other_text():
    assert parse_list('Plan: ```json\n["a", "b"]\n```') == ["a", "b"]
    assert parse_objects('{"agent": "quill"}') == [{"agent": "quill"}]
    assert parse_list("no list") == [] and parse_list("[broken") == []


def test_a_very_small_result_is_not_shown_as_zero():
    assert show_number(calculate("1/300"), "en") == "0.0033"
    assert show_number(calculate("-2*0.001"), "tr") == "-0,002"
    assert show_number(0.0, "en") == "0"


@pytest.mark.parametrize(
    ("text", "evidence", "supported"),
    [
        ("35%", "3.5%", False),
        ("125 people", "12.5 people", False),
        ("1.250", "1,250", True),
        ("1250", "1.250", True),
        ("1250.5", "1.250,50", True),
        ("14.03.2027", "2027-03-14", True),
        ("2027-03-14", "14.03.2027", True),
        ("15.03.2027", "2027-03-14", False),
        ("2.0", "version 2.0", True),
        ("09.03.2027", "9 March 2027", True),
        ("2027-03-09", "9 March 2027", True),
        ("12.10.2027", "12 October 2027", True),
        ("2027-11-12", "12 Kasım 2027", True),
        ("12.10.2027", "12 November 2027", False),
        ("10 photos", "Çekim için", False),
        ("08:30", "08.30", True),
        ("8:30", "08.30", True),
        ("18:00", "18.00", True),
        ("08:45", "08.30", False),
        ("0.35", "35", False),
        ("2027-02-05", "5 February 2027", True),
        ("2027-02-05", "on February 5th, 2027", True),
        ("2027-02-05", "5 Şubat 2027'de", True),
        ("2027-02-05", "05.02.2027", True),
        ("2027-02-05", "5/2/2027", True),
        ("2027-02-05", "2027-02-05", True),
        ("2027-02-05", "15 February 2027", False),
        ("2027-02-05", "5 March 2027, February 6", False),
        ("2027-02-05", "5 people in 2027", False),
        ("2027-13-05", "5 February 2027", False),
    ],
)
def test_a_number_is_supported_only_by_the_same_number(text, evidence, supported):
    assert (unsupported(text, evidence) == []) is supported
