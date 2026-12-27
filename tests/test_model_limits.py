import json

import httpx
import pytest

from agent_crew.llm import HttpChatModel, ServiceUnavailable
from agent_crew.settings import Settings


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
