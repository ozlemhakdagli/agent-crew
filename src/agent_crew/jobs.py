"""The work that runs in the background: a chat message, a meeting, a task and the focus of the day."""

from __future__ import annotations

from datetime import date

from .approvals import propose
from .chat import answer
from .crew import SPEAKERS, WORKERS, active
from .desk import Desk
from .focus import choose_focus
from .meeting import Meeting
from .messages import AppError, Message
from .overview import tasks_by_date
from .runs import Run
from .services import Services
from .store import Store, now


def recover(store: Store) -> None:
    """Work that a restart cut short must not look busy for ever, and the user has to hear what happened."""
    error = Message("interrupted")
    for meeting in store.all("meeting"):
        if meeting["state"] == "running":
            store.update("meeting", meeting["id"], state="failed", error=error.both())
    for task in store.all("task"):
        if task["state"] == "running":
            store.update("task", task["id"], state="open", result=_with_error(task, error))
    for run in store.all("run"):
        unfinished = run["kind"] == "chat" and run["state"] in ("queued", "running")
        if unfinished and store.find("chat", run["subject"]):
            _say(store, run["subject"], "crew", text="", error=error.both())


def _with_error(task: dict, error: Message) -> dict:
    """What an earlier try produced stays."""
    return {**(task["result"] or {"text": ""}), "error": error.both(), "at": now()}


def _say(store: Store, chat_id: str, role: str, **message) -> None:
    store.append("chat", chat_id, "messages", {"role": role, "at": now(), **message})
    store.update("chat", chat_id, updated=now())


def start_chat(services: Services, text: str, chat_id: str | None, language: str) -> dict:
    store = services.store
    chat = store.get("chat", chat_id) if chat_id else store.add("chat", title=text[:80], updated=now(), messages=[])

    def work(run: Run) -> None:
        reply = answer(Desk(services.tools(), run, language, text), history)
        _say(store, chat["id"], "crew", run=run.id, **reply)

    def failed(error: Message, state: str) -> None:
        _say(store, chat["id"], "crew", text="", error=error.both())

    with services.runner.claim(chat["id"]):
        history = store.get("chat", chat["id"])["messages"]
        _say(store, chat["id"], "user", text=text)
        run = services.runner.start("chat", chat["id"], text, work, failed)
    return {"chat": chat["id"], "run": run["id"]}


def start_meeting(services: Services, topic: str, invited: list[str], language: str) -> dict:
    store = services.store
    members = [agent for agent in active(store, SPEAKERS) if agent in invited]  # in this order the reviewer speaks last
    if len(members) < 2:
        raise AppError("no_members")
    title = topic or ("Genel toplantı" if language == "tr" else "General meeting")
    meeting = store.add(
        "meeting",
        title=title,
        topic=topic,
        members=members,
        language=language,
        state="running",
        stage="agenda",
        agenda=[],
        lines=[],
        jobs=[],
        sources=[],
        summary="",
        warnings=[],
        approvals=[],
        error=None,
    )

    def work(run: Run) -> None:
        Meeting(Desk(services.tools(), run, language, topic), meeting).hold()

    def failed(error: Message, state: str) -> None:
        store.update("meeting", meeting["id"], state=state, error=error.both())

    run = services.runner.start("meeting", meeting["id"], title, work, failed)
    store.update("meeting", meeting["id"], run=run["id"])
    return {"meeting": meeting["id"], "run": run["id"]}


def start_task(services: Services, task_id: str, language: str) -> dict:
    store = services.store
    task = store.get("task", task_id)
    if task["owner"] not in WORKERS:
        raise AppError("own_task")

    def work(run: Run) -> None:
        desk = Desk(services.tools(), run, language, task["title"])
        outcome = desk.work(task["owner"], task["title"])
        warnings = desk.audit(outcome.text, outcome.cites)
        result = {
            "text": outcome.text,
            "sources": desk.source_list(),
            "warnings": warnings,
            "approvals": propose(store, run.id, desk.checked(outcome.proposals, warnings)),
            "at": now(),
        }
        store.update("task", task_id, state="done", result=result)

    def failed(error: Message, state: str) -> None:
        store.update("task", task_id, state="open", result=_with_error(task, error))

    with services.runner.claim(task_id):
        store.update("task", task_id, state="running")
        run = services.runner.start("task", task_id, task["title"], work, failed)
        store.update("task", task_id, run=run["id"])
    return {"run": run["id"]}


def start_focus(services: Services, language: str) -> dict:
    tasks = [task for task in tasks_by_date(services.store) if task["state"] == "open"][:20]
    if not tasks:
        raise AppError("no_tasks")

    def work(run: Run) -> None:
        items = choose_focus(Desk(services.tools(), run, language, ""), tasks)
        services.store.put("focus", str(date.today()), items=items)

    with services.runner.claim("focus"):
        run = services.runner.start("focus", "focus", "focus", work)
    return {"run": run["id"]}
