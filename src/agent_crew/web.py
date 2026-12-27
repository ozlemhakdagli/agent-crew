"""The web service and its page."""

from __future__ import annotations

import mimetypes
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import FastAPI, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import chat as chats
from .crew import CREW, SPEAKERS, TEAMS, WORKERS, as_dict
from .desk import Desk, Tools, active, decide, settings_of
from .export import document_file, minutes_file
from .library import MAX_FILE_BYTES, Library
from .llm import BudgetedModel, HttpChatModel, ServiceUnavailable, parse_list
from .meeting import Meeting
from .messages import AppError, Message, NotFound
from .runs import Hub, Run, Runner
from .security import secure
from .settings import Settings, load_settings
from .sources import SearchFunction, search_openalex
from .store import Store, now
from .wipe import Group, count, wipe

STATIC = Path(__file__).parent / "static"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# The Windows registry can map these to text/plain, and browsers then refuse to run the page.
for kind, ending in (("text/javascript", ".js"), ("text/css", ".css"), ("image/svg+xml", ".svg")):
    mimetypes.add_type(kind, ending)

Language = Literal["tr", "en"]
Worker = Literal["spyglass", "logbook", "quill", "almanac", "divider"]
Speaker = Literal["spyglass", "logbook", "quill", "almanac", "divider", "lens"]
Owner = Literal["me", "spyglass", "logbook", "quill", "almanac", "divider"]
Due = Annotated[str, StringConstraints(pattern=r"^(\d{4}-\d{2}-\d{2})?$")]


def text_of(longest: int, shortest: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=shortest, max_length=longest)]


class ChatMessage(BaseModel):
    text: text_of(4000)
    chat: str | None = None
    language: Language = "en"


class NewMeeting(BaseModel):
    topic: text_of(300, 0) = ""
    members: list[Speaker] = Field(default=list(SPEAKERS), max_length=len(SPEAKERS))
    language: Language = "en"


class Note(BaseModel):
    text: text_of(1000)


class NewTask(BaseModel):
    title: text_of(200)
    due: Due = ""
    owner: Owner = "me"


class TaskChange(BaseModel):
    title: text_of(200) | None = None
    due: Due | None = None
    owner: Owner | None = None
    state: Literal["open", "done"] | None = None


class Decision(BaseModel):
    accept: bool
    title: text_of(300) | None = None
    text: text_of(40000) | None = None
    due: Due | None = None
    owner: Owner | None = None


class AgentChange(BaseModel):
    active: bool = True
    note: text_of(500, 0) = ""


class InLanguage(BaseModel):
    language: Language = "en"


class DataChoice(BaseModel):
    groups: list[Group] = Field(min_length=1, max_length=10)


def create_app(settings: Settings | None = None, model=None, papers: SearchFunction | None = None) -> FastAPI:
    settings = settings or load_settings()
    model = model or HttpChatModel(settings)
    papers = papers or partial(search_openalex, api_key=settings.openalex_api_key)
    store = Store(settings.data_dir / "crew.db")
    library = Library(settings.data_dir / "library")
    hub = Hub()
    runner = Runner(store, hub)
    for meeting in store.all("meeting"):
        if meeting["state"] == "running":
            store.update("meeting", meeting["id"], state="failed")
    for task in store.all("task"):
        if task["state"] == "running":
            store.update("task", task["id"], state="open")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await run_in_threadpool(runner.close)

    # The usual /docs page loads scripts from another server, so only the plain description is served.
    app = FastAPI(title="Agent Crew", openapi_url="/api/openapi.json", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.runner = runner
    secure(app, "/api/library", MAX_FILE_BYTES + 1)

    @app.exception_handler(AppError)
    async def show_error(request: Request, error: AppError):
        status = 404 if isinstance(error, NotFound) else 503 if isinstance(error, ServiceUnavailable) else 422
        return JSONResponse({"error": error.message.both()}, status_code=status)

    @app.exception_handler(RequestValidationError)
    async def show_bad_input(request: Request, error: RequestValidationError):
        return JSONResponse({"error": Message("invalid").both()}, status_code=422)  # the input is not echoed

    def tools() -> Tools:
        """Fresh for every run, so each run has its own call limit."""
        return Tools(BudgetedModel(model, settings.max_llm_calls), papers, library, store)

    def changed(what: str) -> None:
        hub.publish(type="changed", what=what, subject="")

    def word(name: str, data: bytes) -> Response:
        header = f"attachment; filename=\"document.docx\"; filename*=UTF-8''{quote(name + '.docx', safe='')}"
        return Response(data, media_type=WORD, headers={"Content-Disposition": header})

    @app.get("/api/status")
    def status():
        return {"ready": model.available(), "model": settings.model}

    @app.get("/api/activity")
    def activity(after: int = 0, wait: Annotated[float, Query(ge=0, le=20)] = 0):
        return hub.after(after, wait)

    # Crew

    @app.get("/api/crew")
    def crew():
        """The agents with their settings and what they did in the last seven days."""
        first = date.today() - timedelta(days=6)
        days = [str(first + timedelta(days=number)) for number in range(7)]
        steps = [step for run in store.all("run", since=days[0]) for step in run["steps"] if step["state"] != "running"]
        members = []
        for agent in CREW.values():
            own = [step for step in steps if step["agent"] == agent.id]
            today = [step for step in own if step["at"][:10] == days[-1]]
            per_day = Counter(step["at"][:10] for step in own)
            members.append(
                {
                    **as_dict(agent),
                    **settings_of(store, agent.id),
                    "today": len(today),
                    "today_seconds": round(sum(step["seconds"] for step in today), 1),
                    "week": [per_day[day] for day in days],
                    "last": max(own, key=lambda step: step["at"], default=None),
                }
            )
        return {"teams": TEAMS, "agents": members, "days": days, "speakers": SPEAKERS, "workers": WORKERS}

    @app.put("/api/crew/{agent}")
    def change_agent(agent: str, body: AgentChange):
        if agent not in CREW:
            raise NotFound("not_found")
        if CREW[agent].fixed and not body.active:
            raise AppError("always_active", name=CREW[agent].name["tr"])
        store.put("agent", agent, active=body.active, note=body.note)
        changed("crew")
        return settings_of(store, agent)

    @app.get("/api/runs")
    def runs(day: Annotated[str, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] | None = None):
        found = store.all("run", since=day) if day else store.all("run", 100)
        return [run for run in found if not day or run["created"][:10] == day]

    @app.post("/api/runs/{run_id}/stop", status_code=204, response_class=Response)
    def stop(run_id: str):
        store.get("run", run_id)
        runner.stop(run_id)

    # Chat

    @app.get("/api/chats")
    def chat_list():
        return [{key: chat[key] for key in ("id", "title", "updated")} for chat in _by_update(store.all("chat"))]

    def _by_update(items: list[dict]) -> list[dict]:
        return sorted(items, key=lambda item: item["updated"], reverse=True)

    @app.get("/api/chats/{chat_id}")
    def chat(chat_id: str):
        return {**store.get("chat", chat_id), "busy": runner.busy(chat_id)}

    @app.delete("/api/chats/{chat_id}", status_code=204, response_class=Response)
    def delete_chat(chat_id: str):
        if runner.busy(chat_id):
            raise AppError("busy")
        store.delete("chat", chat_id)
        store.clear("run", "subject", chat_id)
        changed("chats")

    @app.post("/api/chats/messages", status_code=202)
    def send(body: ChatMessage):
        if body.chat:
            record = store.get("chat", body.chat)
            if runner.busy(record["id"]):
                raise AppError("busy")
        else:
            record = store.add("chat", title=body.text[:80], updated=now(), messages=[])
        history = record["messages"]
        store.append("chat", record["id"], "messages", {"role": "user", "text": body.text, "at": now()})
        store.update("chat", record["id"], updated=now())

        def work(run: Run) -> None:
            reply = chats.answer(Desk(tools(), run, body.language, body.text), history)
            store.append("chat", record["id"], "messages", {"role": "crew", "at": now(), "run": run.id, **reply})
            store.update("chat", record["id"], updated=now())

        def failed(error, state: str) -> None:
            store.append(
                "chat", record["id"], "messages", {"role": "crew", "at": now(), "text": "", "error": error.both()}
            )

        run = runner.start("chat", record["id"], body.text, work, failed)
        return {"chat": record["id"], "run": run["id"]}

    # Meetings

    @app.get("/api/meetings")
    def meetings():
        keys = ("id", "created", "title", "state", "stage", "summary", "members")
        waiting = {item["id"] for item in store.all("approval") if item["state"] == "waiting"}
        return [
            {
                **{key: meeting[key] for key in keys},
                "jobs": [len([job for job in meeting["jobs"] if job["result"]]), len(meeting["jobs"])],
                "waiting": len(waiting.intersection(meeting["approvals"])),
            }
            for meeting in store.all("meeting")
        ]

    @app.post("/api/meetings", status_code=202)
    def open_meeting(body: NewMeeting):
        members = [agent for agent in active(store, SPEAKERS) if agent in body.members]  # the critic speaks last
        if len(members) < 2:
            raise AppError("no_members")
        title = body.topic or ("Genel toplantı" if body.language == "tr" else "General meeting")
        record = store.add(
            "meeting",
            title=title,
            topic=body.topic,
            members=members,
            language=body.language,
            state="running",
            stage="agenda",
            agenda=[],
            lines=[],
            jobs=[],
            sources=[],
            summary="",
            approvals=[],
            error=None,
        )

        def work(run: Run) -> None:
            Meeting(Desk(tools(), run, body.language, body.topic), record).hold()

        def failed(error, state: str) -> None:
            store.update("meeting", record["id"], state=state, error=error.both())

        run = runner.start("meeting", record["id"], title, work, failed)
        store.update("meeting", record["id"], run=run["id"])
        return {"meeting": record["id"], "run": run["id"]}

    @app.get("/api/meetings/{meeting_id}")
    def one_meeting(meeting_id: str):
        return store.get("meeting", meeting_id)

    @app.post("/api/meetings/{meeting_id}/notes", status_code=201)
    def say(meeting_id: str, body: Note):
        if store.get("meeting", meeting_id)["state"] != "running":
            raise AppError("over")
        record = store.append("meeting", meeting_id, "lines", {"agent": "user", "text": body.text})
        hub.publish(type="changed", what="meeting", subject=meeting_id)
        return record

    @app.get("/api/meetings/{meeting_id}/docx")
    def minutes(meeting_id: str):
        record = store.get("meeting", meeting_id)
        return word(record["title"], minutes_file(record))

    @app.delete("/api/meetings/{meeting_id}", status_code=204, response_class=Response)
    def delete_meeting(meeting_id: str):
        if runner.busy(meeting_id):
            raise AppError("busy")
        store.delete("meeting", meeting_id)
        store.clear("run", "subject", meeting_id)
        changed("meetings")

    # Tasks

    @app.get("/api/tasks")
    def tasks():
        return sorted(store.all("task"), key=lambda task: (task["state"] == "done", task["due"] or "9"))

    @app.post("/api/tasks", status_code=201)
    def add_task(body: NewTask):
        task = store.add("task", **body.model_dump(), state="open", result=None)
        changed("tasks")
        return task

    @app.put("/api/tasks/{task_id}")
    def change_task(task_id: str, body: TaskChange):
        if runner.busy(task_id):
            raise AppError("busy")
        task = store.update("task", task_id, **body.model_dump(exclude_none=True))
        changed("tasks")
        return task

    @app.delete("/api/tasks/{task_id}", status_code=204, response_class=Response)
    def delete_task(task_id: str):
        if runner.busy(task_id):
            raise AppError("busy")
        store.delete("task", task_id)
        store.clear("run", "subject", task_id)
        changed("tasks")

    @app.post("/api/tasks/{task_id}/run", status_code=202)
    def run_task(task_id: str, body: InLanguage):
        task = store.get("task", task_id)
        if task["owner"] not in WORKERS:
            raise AppError("own_task")
        if runner.busy(task_id):
            raise AppError("busy")
        store.update("task", task_id, state="running")

        def work(run: Run) -> None:
            desk = Desk(tools(), run, body.language, task["title"])
            outcome = desk.work(task["owner"], task["title"])
            warnings = desk.audit(outcome.text, outcome.cites)
            approvals = [item["id"] for item in desk.propose(outcome.proposals)]
            result = {"text": outcome.text, "sources": desk.source_list(), "warnings": warnings, "approvals": approvals}
            store.update("task", task_id, state="done", result={**result, "at": now()})

        def failed(error, state: str) -> None:
            store.update("task", task_id, state="open", result={"text": "", "error": error.both(), "at": now()})

        run = runner.start("task", task_id, task["title"], work, failed)
        return {"run": run["id"]}

    # Decisions of the user

    @app.get("/api/approvals")
    def approvals():
        return store.all("approval")

    @app.post("/api/approvals/{approval_id}")
    def answer_approval(approval_id: str, body: Decision):
        item = decide(tools(), approval_id, body.accept, body.model_dump(exclude={"accept"}))
        changed("approvals")
        return item

    # Today

    @app.get("/api/today")
    def today():
        day = str(date.today())
        open_tasks = [task for task in tasks() if task["state"] != "done"]
        focus = store.find("focus", day)
        steps = [step for run in runs(day) for step in run["steps"]]
        return {
            "date": day,
            "tasks": open_tasks,
            "waiting": [item for item in store.all("approval") if item["state"] == "waiting"],
            "focus": focus and focus["items"],
            "meeting": next((item for item in meetings() if item["summary"]), None),
            "steps": len(steps),
            "seconds": round(sum(step["seconds"] for step in steps), 1),
            "done": sum(
                task["state"] == "done" and ((task["result"] or {}).get("at") or "")[:10] == day for task in tasks()
            ),
        }

    @app.post("/api/focus", status_code=202)
    def focus(body: InLanguage):
        """The captain picks up to three tasks. Only numbers from the list count, so nothing can be made up."""
        open_tasks = [task for task in tasks() if task["state"] == "open"][:20]
        if not open_tasks:
            raise AppError("no_tasks")
        if runner.busy("focus"):
            raise AppError("busy")

        def work(run: Run) -> None:
            desk = Desk(tools(), run, body.language, "")
            with run.step("compass", desk.words("Günün odağını seçiyor", "Choosing today's focus")):
                rows = "\n".join(f"{n}. {t['title']} (due: {t['due'] or '-'})" for n, t in enumerate(open_tasks, 1))
                ask = (
                    "Choose at most 3 tasks for today. Late and soon due come first. Answer only with a JSON list of "
                    'objects: [{"number": 1, "why": "one short reason"}].'
                )
                answer = desk.ask("compass", ask, f"Today: {date.today()}\nTasks:\n<data>{rows}</data>")
            items, seen = [], set()
            for found in parse_list(answer):
                number = found.get("number") if isinstance(found, dict) else found
                if type(number) is int and 1 <= number <= len(open_tasks) and number not in seen:
                    seen.add(number)
                    why = str(found.get("why") or "")[:200] if isinstance(found, dict) else ""
                    task = open_tasks[number - 1]
                    why = "" if why.strip(" .").lower() == task["title"].strip(" .").lower() else why
                    items.append({"task": task["id"], "why": why})
            items = items or [{"task": task["id"], "why": ""} for task in open_tasks[:3]]
            store.put("focus", str(date.today()), items=items[:3])

        return {"run": runner.start("focus", "focus", "focus", work)["id"]}

    # Documents and memory

    @app.get("/api/library")
    def documents():
        return library.items()

    @app.post("/api/library", status_code=201)
    async def add_document(request: Request, name: Annotated[str, Query(min_length=1, max_length=300)]):
        data = bytearray()
        async for part in request.stream():
            data += part
            if len(data) > MAX_FILE_BYTES:
                raise AppError("file_size", limit=MAX_FILE_BYTES // 1_000_000)
        await run_in_threadpool(library.add, name, bytes(data))
        changed("library")
        return library.items()

    @app.get("/api/library/{document}")
    def read_document(document: str):
        return library.text(document)

    @app.get("/api/library/{document}/docx")
    def document_word(document: str):
        found = library.text(document)
        name = Path(found["name"]).stem
        return word(name, document_file(name, found["text"]))

    @app.delete("/api/library/{document}", status_code=204, response_class=Response)
    def delete_document(document: str):
        if not library.delete(document):
            raise NotFound("not_found")
        changed("library")

    @app.get("/api/memory")
    def memory():
        return store.all("memory")

    @app.post("/api/memory", status_code=201)
    def remember(body: Note):
        note = store.add("memory", text=body.text)
        changed("memory")
        return note

    @app.delete("/api/memory/{note_id}", status_code=204, response_class=Response)
    def forget(note_id: str):
        store.delete("memory", note_id)
        changed("memory")

    # All data

    @app.get("/api/data")
    def data():
        return count(store, library)

    @app.post("/api/data/delete", status_code=204, response_class=Response)
    def delete_data(body: DataChoice):
        with runner.quiet():
            wipe(store, library, body.groups)
            hub.forget()
        changed("data")

    app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app
