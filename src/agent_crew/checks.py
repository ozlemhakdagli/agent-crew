"""What the auditor does: checks that need no model."""

from __future__ import annotations

import ast
import math
import operator
import re

from .messages import Message

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _forms(number: str) -> set[str]:
    """1.250,50 and 1250.5 are the same number; a lone separator can mean thousands or decimals, so keep both."""
    forms = {re.sub(r"[.,]", "", number)}
    last = max(number.rfind("."), number.rfind(","))
    if last > 0:
        whole, part = re.sub(r"[.,]", "", number[:last]), number[last + 1 :].rstrip("0")
        forms.add(f"{whole}.{part}" if part else whole)
    return forms


def unsupported(text: str, evidence: str) -> list[str]:
    """Numbers in the text that the evidence never mentions. Single digits are too common to mean anything."""
    known = {form for number in NUMBER.findall(evidence) for form in _forms(number)}
    return [number for number in NUMBER.findall(text) if len(number) > 1 and not _forms(number) & known]


def audit(text: str, evidence: str, sources: int, cites: bool = True) -> list[Message]:
    problems = []
    cited = [int(number) for group in CITATION.findall(text) for number in group.split(",")]
    if unknown := sorted({number for number in cited if not 1 <= number <= sources}):
        problems.append(Message("unknown_source", numbers=", ".join(map(str, unknown))))
    if cites and sources and not cited:
        problems.append(Message("uncited"))
    body = re.sub(r"(?m)^\s*\d+[.)]\s", "", CITATION.sub("", text))  # list numbers are not claims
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
