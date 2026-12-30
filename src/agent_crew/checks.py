"""What the auditor does: checks that need no model."""

from __future__ import annotations

import ast
import math
import operator
import re

from .messages import Message

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")  # 14.03.2027 is the same day as 2027-03-14
# Only the months with two digits: single digits are not checked.
MONTHS = {"october": "10", "ekim": "10", "november": "11", "kasım": "11", "december": "12", "aralık": "12"}
CLOCK = re.compile(r"\b(\d{1,2}):(\d{2})\b")  # 08:30 is written 08.30 in Turkish
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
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


def unsupported(text: str, evidence: str) -> list[str]:
    """Numbers in the text that the evidence never mentions. Single digits are too common to mean anything."""
    text, evidence = (CLOCK.sub(r"\1.\2", DATE.sub(r"\1 \2 \3", part)) for part in (text, evidence))
    known = {form for number in NUMBER.findall(evidence) for form in _forms(number)}
    known |= {number for month, number in MONTHS.items() if re.search(rf"\b{month}", evidence.lower())}
    return [number for number in NUMBER.findall(text) if len(number.lstrip("0")) > 1 and not _forms(number) & known]


def audit(text: str, evidence: str, sources: int, cites: bool = True) -> list[Message]:
    problems = []
    cited = [int(number) for group in CITATION.findall(text) for number in group.split(",")]
    if unknown := sorted({number for number in cited if not 1 <= number <= sources}):
        problems.append(Message("unknown_source", numbers=", ".join(map(str, unknown))))
    if cites and sources and not cited:
        problems.append(Message("uncited"))
    body = LIST_NUMBER.sub("", CITATION.sub("", text))  # list numbers are not claims
    loose = unsupported(body, evidence)
    if loose:
        problems.append(Message("number", numbers=", ".join(dict.fromkeys(loose))))
    return problems


def calculate(expression: str) -> float:
    """Only numbers, + - * / and brackets. Anything else is a ValueError."""

    def value(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](value(node.left), value(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](value(node.operand))
        raise ValueError("not a sum")

    if len(expression) > 300:
        raise ValueError("too long")
    try:
        return value(ast.parse(expression.strip(), mode="eval").body)
    except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError, MemoryError) as error:
        raise ValueError("not a sum") from error


def show_number(value: float, language: str) -> str:
    """Two decimals; a result below 0.01 keeps its first two digits, so that it does not look like zero."""
    decimals = 1 - math.floor(math.log10(abs(value))) if 0 < abs(value) < 0.01 else 2
    text = f"{value:,.{decimals}f}".rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,")) if language == "tr" else text
