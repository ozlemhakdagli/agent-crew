"""The same click from two open pages at the same moment must count once."""

import time
from concurrent.futures import ThreadPoolExecutor


def at_once(page, path: str, body: dict) -> list[int]:
    store = page.app.state.services.store
    get = store.get

    def slow_get(kind, item_id):
        item = get(kind, item_id)
        time.sleep(0.02)  # wide enough for the others to get in between
        return item

    store.get = slow_get
    try:
        with ThreadPoolExecutor(6) as pool:
            calls = [pool.submit(page.client.post, f"/api{path}", json=body) for _ in range(6)]
            return sorted(call.result().status_code for call in calls)
    finally:
        store.get = get


def test_a_proposal_is_accepted_once(page):
    page.chat("Planla", ("almanac", "Planla"))
    proposal = page.call("GET", "/approvals")[0]
    assert at_once(page, f"/approvals/{proposal['id']}", {"accept": True}) == [200] + [422] * 5
    assert len(page.call("GET", "/tasks")) == 1


def test_a_task_is_started_once(page):
    task = page.call("POST", "/tasks", 201, title="Tara", owner="spyglass")
    page.model.gate.clear()
    assert at_once(page, f"/tasks/{task['id']}/run", {}) == [202] + [422] * 5
    page.model.gate.set()
    page.wait()
    assert len(page.call("GET", "/runs")) == 1


def test_a_chat_takes_one_message_at_a_time(page):
    chat = page.chat("Selam")["id"]
    page.model.gate.clear()
    assert at_once(page, "/chats/messages", {"text": "Bir", "chat": chat}) == [202] + [422] * 5
    page.model.gate.set()
    page.wait()
    assert len(page.call("GET", f"/chats/{chat}")["messages"]) == 4
