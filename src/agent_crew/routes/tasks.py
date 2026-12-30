"""Tasks, done by the user or by an agent."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ..jobs import start_task
from ..overview import tasks_by_date
from .common import NO_CONTENT, App, Due, InLanguage, Owner, text_of

router = APIRouter(prefix="/tasks")


class NewTask(BaseModel):
    title: text_of(200)
    due: Due = ""
    owner: Owner = "me"


class TaskChange(BaseModel):
    title: text_of(200) | None = None
    due: Due | None = None
    owner: Owner | None = None
    state: Literal["open", "done"] | None = None


@router.get("")
def tasks(app: App):
    return tasks_by_date(app.store)


@router.post("", status_code=201)
def add_task(app: App, body: NewTask):
    task = app.store.add("task", **body.model_dump(), state="open", result=None)
    app.changed("tasks")
    return task


@router.put("/{task_id}")
def change_task(app: App, task_id: str, body: TaskChange):
    with app.runner.claim(task_id):
        task = app.store.update("task", task_id, **body.model_dump(exclude_none=True))
    app.changed("tasks")
    return task


@router.delete("/{task_id}", **NO_CONTENT)
def delete_task(app: App, task_id: str):
    app.remove("task", task_id, "tasks")


@router.post("/{task_id}/run", status_code=202)
def run_task(app: App, task_id: str, body: InLanguage):
    return start_task(app, task_id, body.language)
