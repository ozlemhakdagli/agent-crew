"""Input rules and the access to the services that all routes share."""

from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import Depends, Request, Response
from pydantic import BaseModel, StringConstraints

from ..crew import WORKERS
from ..services import Services

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
NO_CONTENT = {"status_code": 204, "response_class": Response}

Language = Literal["tr", "en"]
Owner = Literal["me", *WORKERS]
Due = Annotated[str, StringConstraints(pattern=r"^(\d{4}-\d{2}-\d{2})?$")]


def text_of(longest: int, shortest: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=shortest, max_length=longest)]


class InLanguage(BaseModel):
    language: Language = "en"


class Note(BaseModel):
    text: text_of(1000)


def _services(request: Request) -> Services:
    return request.app.state.services


App = Annotated[Services, Depends(_services)]


def word_file(name: str, data: bytes) -> Response:
    header = f"attachment; filename=\"document.docx\"; filename*=UTF-8''{quote(name + '.docx', safe='')}"
    return Response(data, media_type=WORD, headers={"Content-Disposition": header})
