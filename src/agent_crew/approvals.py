"""Proposals of the crew. Nothing is saved or added on its own: each one waits for the user's yes or no."""

from __future__ import annotations

import re

from .checks import cited
from .library import Library
from .messages import AppError, Message
from .sources import reference
from .store import Store


def everything(store: Store) -> list[dict]:
    """The latest work first, but what one run proposed in its own order, like the steps of a plan."""
    oldest_first = store.all("approval")[::-1]
    began: dict[str, str] = {}
    for item in oldest_first:
        began.setdefault(item["run"], item["created"])
    return sorted(oldest_first, key=lambda item: began[item["run"]], reverse=True)


def waiting(store: Store) -> list[dict]:
    return [item for item in everything(store) if item["state"] == "waiting"]


def with_origin(store: Store, items: list[dict]) -> list[dict]:
    """The proposals with the chat, meeting or task they come from, or None once that was deleted."""
    runs = {run_id: store.find("run", run_id) for run_id in {item["run"] for item in items}}

    def origin(run: dict | None) -> dict | None:
        return run and {"kind": run["kind"], "id": run["subject"], "title": run["title"]}

    return [{**item, "origin": origin(runs[item["run"]])} for item in items]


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


def _with_sources(item: dict) -> str:
    """The draft and a list of the sources that it still names after the user's changes."""
    named = [reference(source) for source in item.get("sources", []) if source["number"] in cited(item["text"])]
    if not named:
        return item["text"]
    title = "Kaynaklar" if item["language"] == "tr" else "Sources"
    return "\n".join([item["text"].rstrip(), "", f"## {title}", "", *(f"- {line}" for line in named)])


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
            library.add(f"{name}.md", _with_sources(item).encode())
        if item["kind"] == "decision":
            answer = Message("approved_note" if accept else "rejected_note", title=item["title"])
            store.add("memory", text=answer.both()[item.get("language", "tr")])
        return store.update("approval", approval_id, **{**item, "state": "approved" if accept else "rejected"})
