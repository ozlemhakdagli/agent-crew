from datetime import date

import pytest

from agent_crew.checks import (
    audit,
    calculate,
    clock_times,
    lettered,
    loose_inputs,
    plain_thousands,
    show_day,
    show_number,
    unsupported,
    without_citations,
)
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
        ("(2027-06-30 - 6 weeks) - 2027-01-20", 119),
    ],
)
def test_days_between_dates_are_counted_by_code(text, days):
    assert calculate(text) == days


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("2027-06-30 - 6 weeks", date(2027, 5, 19)),
        ("'2027-01-20' + 45 days", date(2027, 3, 6)),
        ("2026-12-01 + 3 ay", date(2027, 3, 1)),
        ("2027-01-31 + 1 month", date(2027, 2, 28)),  # a shorter month
        ("2028-02-29 - 1 yıl", date(2027, 2, 28)),
        ("(2027-01-31 + 2 ay + 1 gün)", date(2027, 4, 1)),
    ],
)
def test_a_date_some_time_before_or_after_another_is_found_by_code(text, day):
    assert calculate(text) == day


@pytest.mark.parametrize(
    "text",
    [
        "2026-10-12",
        "2026-12-24 + 2026-11-30",
        "2026-12-24 * 2",
        "2026-02-30 - 2026-02-01",
        "2026-02-30 + 1 week",
        "2026-12-24 + 9999 years",
        "9999-12-24 + 2 weeks",
        "2026-12-24 + 2 weeks * 2",
        "2027-06-30 - 2027-01-20 - 2 weeks",  # not the days since two weeks before January 20
        "2027-06-30 - 2027-01-20 + 3 hafta",
    ],
)
def test_what_makes_no_sense_with_dates_is_refused(text):
    with pytest.raises(ValueError):
        calculate(text)


def test_a_date_is_shown_with_its_day_of_the_week():
    assert show_day(date(2027, 5, 19), "tr") == "2027-05-19 (Çarşamba)"
    assert show_day(date(2027, 5, 23), "en") == "2027-05-23 (Sunday)"


@pytest.mark.parametrize(
    ("text", "hours"),
    [
        ("17:15 - 08:45", 8.5),
        ("01:45 - 22:30", 3.25),  # past midnight
        ("6 * (18:00 - 8:30)", 57),
        ("(12:00 - 08:30) + (17:30 - 13:00) - 30 / 60", 7.5),
        ("(16:05 - 14:20) * 60", 105),
        ("3 * 01:30", 4.5),
    ],
)
def test_hours_between_clock_times_are_counted_by_code(text, hours):
    assert calculate(text) == hours


@pytest.mark.parametrize("text", ["25:00 - 08:00", "24:45 - 22:30", "08:75 - 07:00", "1:2 - 1:1"])
def test_what_is_no_clock_time_is_refused(text):
    with pytest.raises(ValueError):
        calculate(text)


@pytest.mark.parametrize(
    ("expression", "text", "unit", "times"),
    [
        ("hours(08:15, 17:00)", "", "saat", "17:00 - 08:15"),
        ("hours(22.30, 1.45) * 60", "", "dakika", "(1:45 - 22:30) * 60"),
        ("5 * (hours(08:30, 12:00) + hours('13:00', '17:30'))", "", "", "5 * ((12:00 - 08:30) + (17:30 - 13:00))"),
        ("25:20 - 21:50", "", "hours", "01:20 - 21:50"),  # 25:20 is 01:20 on the next day
        ("17.00 - 8.15", "08.15'ten 17.00'ye kadar", "saat", "17:00 - 8:15"),
        ("6 * (18.00 - 08.30)", "08.30 ile 18.00 arasında açık", "hours", "6 * (18:00 - 08:30)"),
        ("(16.05 - 14.20) * 60", "from 14:20 to 16:05", "minutes", "(16:05 - 14:20) * 60"),
        ("17.00 - 8.15", "17.00 TL ve 8.15 TL", "TL", "17.00 - 8.15"),  # prices
        ("17.00 - 8.25", "08.15'ten 17.00'ye kadar", "saat", "17.00 - 8.25"),  # the model counted in decimals itself
        ("7.50 - 1.25", "7,50 saat çalıştım, 1,25 saat mola", "saat", "7.50 - 1.25"),
        ("7.50 - 1.25", "7.50 hours of work with 1.25 hours of breaks", "hours", "7.50 - 1.25"),
    ],
)
def test_clock_times_are_written_in_one_way(expression, text, unit, times):
    assert clock_times(expression, text, unit) == times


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
        ("01:20 - 21:50", "from 9:50 pm to 1:20 am", []),
        ("17:00 - 09:00", "9 am to 5 p.m.", []),
        ("18:00 - 09:00", "9 am to 5 pm", ["18.00"]),
    ],
)
def test_inputs_of_a_sum_that_nobody_gave_are_found(expression, evidence, loose):
    assert loose_inputs(expression, evidence) == loose


@pytest.mark.parametrize(
    ("text", "letters", "nothing"),
    [
        ("It helps [2]. All agree [1, 28].", "It helps (b). All agree (a, ab).", "It helps. All agree."),
        ("items[2] since [2024]", "items[2] since [2024]", "items[2] since [2024]"),  # code and a year
    ],
)
def test_source_numbers_of_another_text_do_not_look_like_ours(text, letters, nothing):
    assert lettered(text) == letters and without_citations(text) == nothing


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
