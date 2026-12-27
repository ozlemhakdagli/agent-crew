"""Deleting data: what goes, what stays, and that nothing is left behind."""

import pytest

from agent_crew.runs import Hub, Runner
from agent_crew.store import Store

EMPTY = {"chats": 0, "meetings": 0, "tasks": 0, "documents": 0, "memory": 0}


def fill(page) -> str:
    """One of everything. Returns the id of the chat."""
    chat = page.chat("Gizli duyuru yaz", ("quill", "Gizli metni yaz"))
    page.call("POST", "/meetings", 202, topic="Gizli konu", language="tr")
    page.wait()
    page.call("POST", "/tasks", 201, title="Vana al")
    page.call("POST", "/focus", 202, language="tr")
    page.wait()
    page.call("POST", "/memory", 201, text="Pazartesi teslim")
    page.client.post("/api/library?name=not.txt", content=b"Bahce 120 kisi.")
    return chat["id"]


def test_everything_chosen_is_gone_without_a_trace(page, tmp_path):
    fill(page)
    counts = page.call("GET", "/data")
    assert all(counts.values()) and counts.keys() == EMPTY.keys()
    seen = page.call("GET", "/activity")["last"] - 20
    page.call("POST", "/data/delete", 204, groups=list(EMPTY))
    assert page.call("GET", "/data") == EMPTY
    assert page.call("GET", "/runs") == [] and page.call("GET", "/approvals") == []
    assert page.call("GET", "/today")["focus"] is None
    assert "Gizli" not in str(page.call("GET", f"/activity?after={seen}"))
    assert b"Gizli" not in (tmp_path / "crew.db").read_bytes()
    assert list((tmp_path / "library").iterdir()) == []


def test_only_the_chosen_groups_are_deleted(page):
    fill(page)
    before = page.call("GET", "/data")
    page.call("POST", "/data/delete", 204, groups=["chats"])
    assert page.call("GET", "/data") == {**before, "chats": 0}
    assert {run["kind"] for run in page.call("GET", "/runs")} == {"meeting", "focus"}


def test_settings_of_the_agents_stay(page):
    page.call("PUT", "/crew/quill", active=False, note="Kısa yaz")
    page.call("POST", "/data/delete", 204, groups=list(EMPTY))
    quill = next(agent for agent in page.call("GET", "/crew")["agents"] if agent["id"] == "quill")
    assert not quill["active"] and quill["note"] == "Kısa yaz"


def test_nothing_is_deleted_while_the_crew_works(page):
    page.call("POST", "/memory", 201, text="Kalsın")
    page.model.gate.clear()
    page.call("POST", "/chats/messages", 202, text="Selam", language="tr")
    answer = page.call("POST", "/data/delete", 422, groups=["memory"])
    page.model.gate.set()
    page.wait()
    assert "çalışıyor" in answer["error"]["tr"] and page.call("GET", "/data")["memory"] == 1


@pytest.mark.parametrize("groups", [[], ["agents"], ["chats", "x"]])
def test_an_empty_or_unknown_choice_deletes_nothing(page, groups):
    page.call("POST", "/memory", 201, text="Kalsın")
    page.call("POST", "/data/delete", 422, groups=groups)
    assert page.call("GET", "/data")["memory"] == 1


def test_a_damaged_document_is_deleted_too(page, tmp_path):
    (tmp_path / "library").mkdir(exist_ok=True)
    (tmp_path / "library" / "broken.json").write_text("{")
    page.call("POST", "/data/delete", 204, groups=["documents"])
    assert list((tmp_path / "library").iterdir()) == []


@pytest.mark.parametrize("kind", ["chats", "meetings", "tasks"])
def test_deleting_one_item_deletes_its_history(page, kind):
    kept = page.chat("Kalacak")["id"]
    if kind == "chats":
        gone = page.chat("Gizli mesaj")["id"]
    elif kind == "meetings":
        gone = page.call("POST", "/meetings", 202, topic="Gizli konu", language="tr")["meeting"]
    else:
        gone = page.call("POST", "/tasks", 201, title="Gizli iş", owner="quill")["id"]
        page.call("POST", f"/tasks/{gone}/run", 202, language="tr")
    page.wait()
    page.call("DELETE", f"/{kind}/{gone}", 204)
    assert [run["subject"] for run in page.call("GET", "/runs")] == [kept]


def test_old_items_do_not_disappear_from_the_lists(tmp_path):
    store = Store(tmp_path / "crew.db")
    for number in range(501):
        store.add("task", title=str(number))
    assert len(store.all("task")) == 501 and len(store.all("task", 20)) == 20


def test_a_job_is_released_even_when_its_error_cannot_be_kept(tmp_path):
    def broken(*_):
        raise RuntimeError("x")

    store = Store(tmp_path / "crew.db")
    runner = Runner(store, Hub())
    runner.start("chat", "a", "t", broken, broken)
    runner.close()
    assert not runner.busy("a") and store.all("run")[0]["state"] == "failed"
