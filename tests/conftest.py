from __future__ import annotations

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from agent_crew.settings import Settings
from agent_crew.sources import Source
from agent_crew.store import Store
from agent_crew.web import create_app

PAPER = Source("https://example.org/a", "Drip irrigation", 2024, "Drip irrigation saved 32 percent of the water.")


class FakeModel:
    """Answers by what the instruction asks for, so no test needs a real server."""

    def available(self):
        return True

    def __init__(self):
        self.plan: list = []
        self.answers = {
            "Decide who should handle": lambda: json.dumps(self.plan),
            "Write one English search query": "drip irrigation water",
            "Write search words": "belge document",
            "Do the task from the sources": "Damla sulama suyun yüzde 32'sini korudu [1].",
            "Do the task.": "Belgede böyle yazıyor [1].",
            "Write the requested text": "# Duyuru\n\nMetin.",
            "Break the work into": '[{"title": "Vana seç", "due": "", "owner": "me"},'
            ' {"title": "Tara", "due": "", "owner": "spyglass"}]',
            "Set up the sums": '[{"label": "Toplam", "expression": "3 * 1250.5", "unit": "TL"}]',
            "Check the work against": '{"verdict": "good", "note": ""}',
            "Combine the findings": "Birleşik cevap [1].",
            "Answer the user directly": "Merhaba!",
            "You open a crew meeting": '["Su tasarrufu", "Bütçe"]',
            "speak last": "En zayıf nokta ölçüm.",
            "You are in a crew meeting": "Önerim ölçmek.",
            "Give out the work": '[{"agent": "spyglass", "task": "Makale bul", "why": "kanıt"},'
            ' {"agent": "ghost", "task": "x"}]',
            "Name at most 2 decisions": '["Bütçe artırılsın mı?"]',
            "Close the meeting": "- Makale bulundu.",
            "Choose at most 3 tasks": '[{"number": 1, "why": "tarihi yakın"}, {"number": 99, "why": "yok"}]',
        }
        self.seen: list[tuple[str, str]] = []
        self.gate = threading.Event()
        self.gate.set()

    def complete(self, system: str, user: str) -> str:
        self.gate.wait(5)
        self.seen.append((system, user))
        for key, answer in self.answers.items():
            if key in system:
                answer = answer.pop(0) if isinstance(answer, list) else answer
                return answer() if callable(answer) else answer
        raise AssertionError(f"no answer for: {system[:200]}")

    def asked(self, key: str) -> list[str]:
        return [user for system, user in self.seen if key in system]


class Page:
    def __init__(self, folder):
        self.model = FakeModel()
        self.found = [PAPER]
        self.app = create_app(Settings(data_dir=folder), self.model, lambda query: self.found)
        self.client = TestClient(self.app, base_url="http://localhost")

    def call(self, method: str, path: str, status: int = 200, **body):
        response = self.client.request(method, f"/api{path}", json=body or None)
        assert response.status_code == status, response.text
        return response.json() if "json" in response.headers.get("content-type", "") else response

    def wait(self) -> dict:
        """The latest run, once it has ended."""
        for _ in range(500):
            run = self.call("GET", "/runs")[0]
            if run["state"] not in ("queued", "running"):
                return run
            time.sleep(0.01)
        raise AssertionError("the run did not end")

    def chat(self, text: str, *plan: tuple[str, str], chat: str | None = None) -> dict:
        self.model.plan = [{"agent": agent, "task": task} for agent, task in plan]
        sent = self.call("POST", "/chats/messages", 202, text=text, chat=chat, language="tr")
        self.wait()
        return self.call("GET", f"/chats/{sent['chat']}")


@pytest.fixture
def page(tmp_path):
    page = Page(tmp_path)
    yield page
    page.model.gate.set()
    page.app.state.services.close()


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "crew.db")
    yield store
    store.close()
