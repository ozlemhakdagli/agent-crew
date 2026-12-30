"""The coordinator picks the tasks of the day."""

from __future__ import annotations

from datetime import date

from .desk import Desk
from .llm import parse_list

MAX_FOCUS = 3
CHOOSE = (
    "Choose at most 3 tasks for today. Late and soon due come first. Answer only with a JSON list of "
    'objects: [{"number": 1, "why": "one short reason"}].'
)


def _plain(text: str) -> str:
    return text.strip(" .").lower()


def choose_focus(desk: Desk, tasks: list[dict]) -> list[dict]:
    """Only numbers from the list count, so no task can be made up. Without a usable answer the first tasks are kept."""
    with desk.run.step("compass", desk.words("Günün odağını seçiyor", "Choosing today's focus")):
        rows = "\n".join(f"{n}. {task['title']} (due: {task['due'] or '-'})" for n, task in enumerate(tasks, 1))
        answer = desk.ask("compass", CHOOSE, f"Today: {date.today()}\nTasks:\n<data>{rows}</data>")
    reasons: dict[int, str] = {}
    for found in parse_list(answer):
        found = found if isinstance(found, dict) else {"number": found}
        number = found.get("number")
        if type(number) is int and 1 <= number <= len(tasks) and number not in reasons:
            reasons[number] = str(found.get("why") or "")[:200]
    chosen = [(tasks[number - 1], why) for number, why in reasons.items()] or [(task, "") for task in tasks]
    return [
        {"task": task["id"], "why": "" if _plain(why) == _plain(task["title"]) else why}
        for task, why in chosen[:MAX_FOCUS]
    ]
