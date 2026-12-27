import json

import httpx
import pytest

from agent_crew.llm import HttpChatModel, ServiceUnavailable, UnusableAnswer
from agent_crew.settings import Settings, load_settings


def test_an_endless_answer_is_limited():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content)["max_tokens"])
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    HttpChatModel(Settings(max_answer_tokens=50), httpx.MockTransport(handler)).complete("s", "u")
    assert seen == [50]


def test_a_slow_model_is_not_called_unreachable():
    def slow(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(ServiceUnavailable) as error:
        HttpChatModel(Settings(timeout_seconds=7), httpx.MockTransport(slow)).complete("s", "u")
    assert "7" in error.value.message.both()["en"] and "reached" not in error.value.message.both()["en"]


def answering(seen: list, refuse: bool = False):
    def server(request):
        body = json.loads(request.content)
        seen.append(body)
        if refuse and "reasoning_effort" in body:
            return httpx.Response(400, json={"error": "unknown field reasoning_effort"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})

    return httpx.MockTransport(server)


def test_the_model_is_asked_not_to_think_at_length():
    seen = []
    HttpChatModel(Settings(), answering(seen)).complete("s", "u")
    assert seen[0]["reasoning_effort"] == "none"


def test_a_server_that_does_not_know_the_thinking_switch_still_works():
    seen = []
    model = HttpChatModel(Settings(), answering(seen, refuse=True))
    assert model.complete("s", "u") == "ok" and model.complete("s", "u") == "ok"
    assert ["reasoning_effort" in body for body in seen] == [True, False, False]


def test_the_thinking_switch_can_be_left_to_the_server(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "default")
    seen = []
    HttpChatModel(load_settings(tmp_path / "none"), answering(seen)).complete("s", "u")
    assert "reasoning_effort" not in seen[0]


@pytest.mark.parametrize("problem", [UnusableAnswer("model_cut"), ServiceUnavailable("model_slow", seconds="120")])
def test_finished_work_is_kept_when_the_review_fails(page, problem):
    def fail():
        raise problem

    page.model.answers["Check the work against"] = fail
    reply = page.chat("Kanıt?", ("spyglass", "Bul"))["messages"][1]
    assert "yüzde 32" in reply["text"] and "error" not in reply
    assert [warning["tr"] for warning in reply["warnings"]] == ["Değerlendirme yapılamadı; metni kendin kontrol et."]
    assert page.wait()["state"] == "done"
