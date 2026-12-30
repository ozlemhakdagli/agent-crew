"""Conversations with the crew."""

from fastapi import APIRouter

from ..jobs import start_chat
from .common import NO_CONTENT, App, InLanguage, text_of

router = APIRouter(prefix="/chats")


class ChatMessage(InLanguage):
    text: text_of(4000)
    chat: str | None = None


@router.get("")
def chats(app: App):
    newest_first = sorted(app.store.all("chat"), key=lambda chat: chat["updated"], reverse=True)
    return [{key: chat[key] for key in ("id", "title", "updated")} for chat in newest_first]


@router.get("/{chat_id}")
def chat(app: App, chat_id: str):
    return {**app.store.get("chat", chat_id), "busy": app.runner.busy(chat_id)}


@router.delete("/{chat_id}", **NO_CONTENT)
def delete_chat(app: App, chat_id: str):
    app.remove("chat", chat_id, "chats")


@router.post("/messages", status_code=202)
def send(app: App, body: ChatMessage):
    return start_chat(app, body.text, body.chat, body.language)
