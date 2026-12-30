"""What the pages show, worked out from the records."""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .approvals import waiting
from .crew import CREW, as_dict, settings_of
from .store import Store

MEETING_KEYS = ("id", "created", "title", "state", "stage", "summary", "members")


def tasks_by_date(store: Store) -> list[dict]:
    """Open tasks first, the soonest at the top; tasks without a date come after the others."""
    return sorted(store.all("task"), key=lambda task: (task["state"] == "done", task["due"] or "9"))


def runs_of(store: Store, day: str) -> list[dict]:
    return [run for run in store.all("run", since=day) if run["created"][:10] == day]


def meeting_rows(store: Store) -> list[dict]:
    open_ids = {item["id"] for item in waiting(store)}
    return [
        {
            **{key: meeting[key] for key in MEETING_KEYS},
            "jobs": [sum(bool(job["result"]) for job in meeting["jobs"]), len(meeting["jobs"])],
            "waiting": len(open_ids.intersection(meeting["approvals"])),
        }
        for meeting in store.all("meeting")
    ]


def last_week() -> list[str]:
    first = date.today() - timedelta(days=6)
    return [str(first + timedelta(days=number)) for number in range(7)]


def crew_rows(store: Store, days: list[str]) -> list[dict]:
    """The agents with their settings and what they did on these days."""
    steps = [step for run in store.all("run", since=days[0]) for step in run["steps"] if step["state"] != "running"]
    rows = []
    for agent in CREW.values():
        own = [step for step in steps if step["agent"] == agent.id]
        per_day = Counter(step["at"][:10] for step in own)
        rows.append(
            {
                **as_dict(agent),
                **settings_of(store, agent.id),
                "today": per_day[days[-1]],
                "today_seconds": round(sum(step["seconds"] for step in own if step["at"][:10] == days[-1]), 1),
                "week": [per_day[day] for day in days],
                "last": max(own, key=lambda step: step["at"], default=None),
            }
        )
    return rows


def today(store: Store) -> dict:
    day = str(date.today())
    tasks = tasks_by_date(store)
    focus = store.find("focus", day)
    steps = [step for run in runs_of(store, day) for step in run["steps"]]
    return {
        "date": day,
        "tasks": [task for task in tasks if task["state"] != "done"],
        "waiting": waiting(store),
        "focus": focus and focus["items"],
        "meeting": next((meeting for meeting in meeting_rows(store) if meeting["summary"]), None),
        "steps": len(steps),
        "seconds": round(sum(step["seconds"] for step in steps), 1),
        "done": sum(task["state"] == "done" and _finished_on(task) == day for task in tasks),
    }


def _finished_on(task: dict) -> str:
    return ((task["result"] or {}).get("at") or "")[:10]
