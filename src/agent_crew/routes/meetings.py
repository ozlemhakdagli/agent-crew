"""Meetings of the crew."""

from typing import Literal

from fastapi import APIRouter
from pydantic import Field

from ..crew import SPEAKERS
from ..export import minutes_file
from ..jobs import start_meeting
from ..messages import AppError
from ..overview import meeting_rows
from .common import NO_CONTENT, App, InLanguage, Note, text_of, word_file

router = APIRouter(prefix="/meetings")


class NewMeeting(InLanguage):
    topic: text_of(300, 0) = ""
    members: list[Literal[SPEAKERS]] = Field(default=list(SPEAKERS), max_length=len(SPEAKERS))


@router.get("")
def meetings(app: App):
    return meeting_rows(app.store)


@router.post("", status_code=202)
def open_meeting(app: App, body: NewMeeting):
    return start_meeting(app, body.topic, body.members, body.language)


@router.get("/{meeting_id}")
def meeting(app: App, meeting_id: str):
    return app.store.get("meeting", meeting_id)


@router.post("/{meeting_id}/notes", status_code=201)
def say(app: App, meeting_id: str, body: Note):
    if app.store.get("meeting", meeting_id)["state"] != "running":
        raise AppError("over")
    record = app.store.append("meeting", meeting_id, "lines", {"agent": "user", "text": body.text})
    app.changed("meeting", meeting_id)
    return record


@router.get("/{meeting_id}/docx")
def minutes(app: App, meeting_id: str):
    record = app.store.get("meeting", meeting_id)
    return word_file(record["title"], minutes_file(record))


@router.delete("/{meeting_id}", **NO_CONTENT)
def delete_meeting(app: App, meeting_id: str):
    app.remove("meeting", meeting_id, "meetings")
