"""Proposals of the crew. Nothing is saved or added on its own: each one waits for the user's yes or no."""

from __future__ import annotations

import re

from .library import Library
from .messages import AppError, Message
from .store import Store


def waiting(store: Store) -> list[dict]:
    return [item for item in store.all("approval") if item["state"] == "waiting"]


def propose(store: Store, run_id: str, proposals: list[dict]) -> list[str]:
    """Keep the proposals for the user and return their ids. One that already waits is not added twice."""
    known = {(item["kind"], item["title"]): item for item in waiting(store)}
    ids = []
    for proposal in proposals:
        same = known.get((proposal["kind"], proposal["title"]))
        if not same or same.get("text") != proposal.get("text"):
            same = store.add("approval", state="waiting", run=run_id, **proposal)
        ids.append(same["id"])
    return ids


def decide(store: Store, library: Library, approval_id: str, accept: bool, changes: dict) -> dict:
    """Only a yes creates the task or saves the document. A decision is remembered either way."""
    with store.exclusive():
        item = store.get("approval", approval_id)
        if item["state"] != "waiting":
            raise AppError("already_decided")
        item |= {key: value for key, value in changes.items() if value is not None and key in item}
        if accept and item["kind"] == "task":
            store.add("task", title=item["title"], due=item["due"], owner=item["owner"], state="open", result=None)
        if accept and item["kind"] == "document":
            name = re.sub(r'[\\/:*?"<>|]+', " ", item["title"]).strip()[:120] or "document"
            library.add(f"{name}.md", item["text"].encode())
        if item["kind"] == "decision":
            answer = Message("approved_note" if accept else "rejected_note", title=item["title"])
            store.add("memory", text=answer.both()[item.get("language", "tr")])
        return store.update("approval", approval_id, **{**item, "state": "approved" if accept else "rejected"})
