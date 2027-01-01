"""What the auditor does: checks that need no model."""

from __future__ import annotations

import ast
import math
import operator
import re
from calendar import monthrange
from datetime import date, timedelta

from .messages import Message

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")  # 14.03.2027 is the same day as 2027-03-14
MONTHS = (
    "january|ocak",
    "february|şubat",
    "march|mart",
    "april|nisan",
    "may|mayıs",
    "june|haziran",
    "july|temmuz",
    "august|ağustos",
    "september|eylül",
    "october|ekim",
    "november|kasım",
    "december|aralık",
)
WEEKDAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")  # Python knows the English ones
ISO_DATE = re.compile(r"""["']?\b(\d{4}-\d{2}-\d{2})\b["']?""")
UNITS = {"day": (0, 1), "week": (0, 7), "month": (1, 0), "year": (12, 0)}  # in months and days
UNITS |= {"gün": UNITS["day"], "hafta": UNITS["week"], "ay": UNITS["month"], "yıl": UNITS["year"]}
MOVED_DATE = re.compile(rf"{ISO_DATE.pattern}\s*([-+])\s*(\d{{1,4}})\s*({'|'.join(UNITS)})s?\b")
CLOCK = re.compile(r"\b(\d{1,2}):(\d{2})\b")  # 08:30 is written 08.30 in Turkish
PM = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*p\.?m\b", re.IGNORECASE)
TIME = r"""["']?\b([01]?\d|2[0-3]):([0-5]\d)\b["']?"""
TIME_UNIT = r"(?:saat|dakika|hour|minute|min\b|h\b)"
PERCENTAGE = re.compile(rf"(?:%|yüzde)\s*({NUMBER.pattern})|({NUMBER.pattern})\s*(?:%|percent)", re.IGNORECASE)
TIMES_100 = re.compile(r"\*\s*100(?:\.0+)?(?![\d.])|(?<![\d.])100(?:\.0+)?\s*\*")  # makes a share a percentage
CALENDAR = "12 24 52 60 365"  # months, hours, weeks, minutes and days: a sum may use them without a source
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
FOREIGN = re.compile(r"(?<!\w)\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\]")  # of another text; items[2] and [2024] are none
LIST_NUMBER = re.compile(r"(?m)^\s*\d+[.)]\s")
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _forms(number: str) -> set[str]:
    """1.250,50 and 1250.5 are the same number. Three digits after a lone separator can be thousands or decimals."""
    *whole, part = re.split(r"[.,]", number)
    if not whole:
        return {number.lstrip("0") or "0"}  # 09.03 and 9 March name the same day
    joined = "".join(whole).lstrip("0") or "0"
    forms = {f"{joined}.{part}".rstrip("0").rstrip(".")}
    if len(part) == 3:
        forms.add((joined + part).lstrip("0") or "0")
    return forms


def _names_day(evidence: str, iso: str) -> bool:
    """Whether the day and the month stand together, as in 2027-02-05, 5 February, February 5 or 05.02."""
    month, day = int(iso[5:7]), int(iso[8:])
    if not 1 <= month <= 12:
        return False
    name = MONTHS[month - 1]
    forms = rf"{iso}|0?{day}[./]0?{month}|0?{day}(?:st|nd|rd|th)?(?: of)? (?:{name})|(?:{name}) 0?{day}"
    return bool(re.search(rf"(?<!\d)(?:{forms})(?!\d)", evidence.lower()))


def _known(evidence: str) -> set[str]:
    evenings = [f"{int(hour) % 12 + 12}.{minute or '00'}" for hour, minute in PM.findall(evidence)]  # 5 pm is 17:00
    known = {form for number in [*NUMBER.findall(evidence), *evenings] for form in _forms(number)}
    # Only the months with two digits: single digits are not checked.
    return known | {
        str(n) for n, names in enumerate(MONTHS, 1) if n > 9 and re.search(rf"\b(?:{names})", evidence.lower())
    }


def unsupported(text: str, evidence: str) -> list[str]:
    """Numbers in the text that the evidence never mentions. Single digits are too common to mean anything."""
    made_up = [day for day in ISO_DATE.findall(text) if not _names_day(evidence, day)]
    for day in made_up:
        text = text.replace(day, "")
    text, evidence = (CLOCK.sub(r"\1.\2", DATE.sub(r"\1 \2 \3", part)) for part in (text, evidence))
    known = _known(evidence)
    return made_up + [
        number for number in NUMBER.findall(text) if len(number.lstrip("0")) > 1 and not _forms(number) & known
    ]


def loose_inputs(expression: str, evidence: str) -> list[str]:
    """The numbers of a sum that nobody gave. 18 percent may be written as 0.18, 0.82 or 1.18."""
    known = _known(evidence)

    def without_percentage(match: re.Match) -> str:
        number = float(match[0])
        given = number < 1 and not unsupported(f"{number * 100:g}", evidence)
        return "" if given or _forms(f"{abs(1 - number) * 100:g}") & known else match[0]

    if "/" in expression:
        expression = TIMES_100.sub("", expression)
    expression = re.sub(r"(?<![\d.])[01]?\.\d+(?![\d.])", without_percentage, expression)
    return unsupported(expression, f"{evidence}\n{CALENDAR}")


def plain_thousands(expression: str, text: str, language: str) -> str:
    """1.850 copied as it stands from a Turkish text is 1850: a decimal there would have a comma."""

    def plain(match: re.Match) -> str:
        number = match[0]
        copied = language == "tr" and re.search(rf"(?<![\d.,]){re.escape(number)}(?!\.?\d)", text)
        return number.replace(".", "") if copied or number.count(".") > 1 else number

    return re.sub(r"(?<![\d.])[1-9]\d{0,2}(?:\.\d{3})+(?![\d.])", plain, expression)


def clock_times(expression: str, text: str, unit: str) -> str:
    """Write hours(08:15, 17:00) as 17:00 - 08:15, and the same for 17.00 - 8.15 if the text has these as clock times.

    Taken as decimals that last one would give 8.85 hours instead of 8.75.
    """

    def with_colons(match: re.Match) -> str:
        known = all(
            re.search(rf"(?<![\d.,:])0?{int(hour)}[.:]{minute}(?![\d:]|[.,]\d|\s*{TIME_UNIT})", text)
            for hour, minute in (match.group(1, 2), match.group(3, 4))
        )
        return match[0].replace(".", ":") if known else match[0]

    expression = re.sub(
        r"""hours\(["'\s]*(\d{1,2})[:.](\d{2})["'\s]*,["'\s]*(\d{1,2})[:.](\d{2})["'\s]*\)""",
        r"(\3:\4 - \1:\2)",
        expression,
    )
    expression = re.sub(r"^\(([^()]*)\)$", r"\1", expression.strip())
    expression = re.sub(r"\b(2[4-9]|3\d)(?=:[0-5]\d\b)", lambda match: f"{int(match[0]) - 24:02}", expression)
    if re.match(TIME_UNIT, unit, re.IGNORECASE):
        time = r"(\d{1,2})\.([0-5]\d)"
        expression = re.sub(rf"(?<![\d.:]){time}\s*-\s*{time}(?![\d.:])", with_colons, expression)
    return expression


def points(expression: str, text: str, unit: str) -> str:
    """From 3% to 5% is 2 points. Written as (5 - 3) * 100, the model multiplied what was a percentage already."""
    match = re.fullmatch(r"\(\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*\)\s*\*\s*100", expression.strip())
    if not match or not re.match(r"%|percent|yüzde|point|puan", unit, re.IGNORECASE):
        return expression
    percentages = {
        form for groups in PERCENTAGE.findall(text) for number in filter(None, groups) for form in _forms(number)
    }
    return f"{match[1]} - {match[2]}" if all(_forms(number) & percentages for number in match.groups()) else expression


def _hours(match: re.Match) -> str:
    """The hours from one time of the day to the next, past midnight too. A lone 1:30 is one hour and a half."""
    hour, minute, earlier_hour, earlier_minute = (int(part or 0) for part in match.groups())
    minutes = hour * 60 + minute
    if match[3]:
        minutes = (minutes - earlier_hour * 60 - earlier_minute) % (24 * 60)
    return f"({minutes / 60})"


def repeats_result(text: str, sums: str) -> bool:
    """Whether the text names at least one result of the sums, which are written as = **4** or = **2027-05-19 (…)**."""
    text = CITATION.sub("", text)
    if any(_names_day(text, day) for day in re.findall(r"= \*\*(\d{4}-\d{2}-\d{2})", sums)):
        return True
    named = _known(text)
    return any(_forms(number) & named for number in re.findall(rf"= \*\*-?({NUMBER.pattern})\*\*", sums))


def cited(text: str) -> set[int]:
    """The source numbers that the text names."""
    return {int(number) for group in CITATION.findall(text) for number in group.split(",")}


def without_citations(text: str) -> str:
    """Source numbers belong to one text. In an answer, [2] would name a source that a note never meant."""
    return re.sub(rf"\s*{FOREIGN.pattern}", "", text)


def lettered(text: str) -> str:
    """[2, 5] of a document becomes (b, e). The model would copy a number, even (2), as one of our sources."""

    def letters(number: int) -> str:
        return letters((number - 1) // 26) + chr(ord("a") + (number - 1) % 26) if number else ""

    return FOREIGN.sub(lambda match: f"({', '.join(letters(int(part)) for part in match[1].split(','))})", text)


def audit(text: str, evidence: str, sources: int, cites: bool = True) -> list[Message]:
    problems = []
    named = cited(text)
    if unknown := sorted(number for number in named if not 1 <= number <= sources):
        problems.append(Message("unknown_source", numbers=", ".join(map(str, unknown))))
    if cites and sources and not named:
        problems.append(Message("uncited"))
    body = LIST_NUMBER.sub("", CITATION.sub("", text))  # list numbers are not claims
    loose = unsupported(body, evidence)
    if loose:
        problems.append(Message("number", numbers=", ".join(dict.fromkeys(loose))))
    return problems


def _move(match: re.Match) -> str:
    """The date so many days, weeks, months or years away. In a shorter month it is the last day."""
    if re.search(r"[-+*/]\s*$", match.string[: match.start()]):
        raise ValueError("a - b + 2 weeks does not move b")
    start, count = date.fromisoformat(match[1]), int(match[2] + match[3])
    months, days = (part * count for part in UNITS[match[4]])
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    last = monthrange(year, month + 1)[1]
    return str(date(year, month + 1, min(start.day, last)) + timedelta(days=days))


def calculate(expression: str) -> float | date:
    """Only numbers, + - * / and brackets; a date minus a date gives days, a time minus a time gives hours.

    2027-06-30 - 6 weeks gives a date. Anything else is a ValueError.
    """

    def value(node: ast.AST) -> float | date:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return date.fromisoformat(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            left, right = value(node.left), value(node.right)
            if isinstance(node.op, ast.Sub) and isinstance(left, date) and isinstance(right, date):
                return (left - right).days
            return OPERATORS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](value(node.operand))
        raise ValueError("not a sum")

    if len(expression) > 300:
        raise ValueError("too long")
    try:
        moved = expression.strip()
        while MOVED_DATE.search(moved):  # once for each part of "+ 1 month + 1 day"
            moved = MOVED_DATE.sub(_move, moved)
        plain = re.sub(rf"{TIME}(?:\s*-\s*{TIME})?", _hours, ISO_DATE.sub(r'"\1"', moved))
        result = value(ast.parse(plain, mode="eval").body)
    except (SyntaxError, TypeError, ZeroDivisionError, OverflowError, RecursionError, MemoryError) as error:
        raise ValueError("not a sum") from error
    if isinstance(result, date) and moved == expression.strip():
        raise ValueError("not a sum")
    return result


def show_day(day: date, language: str) -> str:
    return f"{day} ({WEEKDAYS[day.weekday()]})" if language == "tr" else f"{day} ({day:%A})"


def show_number(value: float, language: str) -> str:
    """Two decimals; a result below 0.01 keeps its first two digits, so that it does not look like zero."""
    decimals = 1 - math.floor(math.log10(abs(value))) if 0 < abs(value) < 0.01 else 2
    text = f"{value:,.{decimals}f}".rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,")) if language == "tr" else text
