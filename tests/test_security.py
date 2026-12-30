"""What a hostile page, file or request may try."""

from io import BytesIO

import pytest
from conftest import FakeModel
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from agent_crew.settings import Settings, load_settings
from agent_crew.web import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(
        create_app(Settings(data_dir=tmp_path), FakeModel(), lambda query: []), base_url="http://localhost"
    )


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_other_websites_and_other_local_ports_cannot_use_the_api(client, site):
    for method in ("GET", "POST"):
        assert client.request(method, "/api/tasks", headers={"Sec-Fetch-Site": site}).status_code == 403


def test_a_foreign_origin_is_refused_even_without_fetch_headers(client):
    assert client.post("/api/tasks", json={"title": "x"}, headers={"Origin": "http://evil.test"}).status_code == 403
    assert client.post("/api/tasks", json={"title": "x"}, headers={"Origin": "null"}).status_code == 403
    own = client.post("/api/tasks", json={"title": "RAG"}, headers={"Origin": "http://localhost"})
    assert own.status_code == 201


def test_a_rebound_host_name_is_refused(client):
    assert client.get("/api/status", headers={"Host": "evil.test"}).status_code == 400


def test_every_answer_carries_the_security_headers(client):
    for path in ("/", "/api/status", "/nothing"):
        headers = client.get(path).headers
        assert "default-src 'self'" in headers["content-security-policy"]
        assert "'unsafe" not in headers["content-security-policy"]
        assert headers["x-content-type-options"] == "nosniff" and headers["referrer-policy"] == "no-referrer"


def test_a_huge_body_is_cut_off_with_or_without_a_declared_length(client):
    def drip():
        for _ in range(40):
            yield b"x" * 65536

    big = client.post("/api/tasks", content=b"x" * 2_500_000, headers={"Content-Type": "application/json"})
    streamed = client.post("/api/tasks", content=drip(), headers={"Content-Type": "application/json"})
    assert big.status_code == streamed.status_code == 413 and "tr" in big.json()["error"]


def test_wrong_input_gets_a_plain_message_and_is_not_echoed(client):
    answer = client.post("/api/tasks", json={"title": "<script>" * 100})
    assert answer.status_code == 422 and set(answer.json()["error"]) == {"tr", "en"} and "script" not in answer.text


@pytest.mark.parametrize(
    "path", ["/api/library/..%2f..%2f.env", "/%2e%2e/%2e%2e/pyproject.toml", "/api/runs/x' or 1=1"]
)
def test_paths_and_ids_cannot_reach_files_or_other_rows(client, path):
    assert client.get(path).status_code == 404


def test_keys_do_not_show_in_logs():
    settings = Settings(api_key="top-secret", openalex_api_key="hidden-key")
    assert "top-secret" not in repr(settings) and "hidden-key" not in repr(settings)


def test_the_model_address_must_be_http(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "file:///etc/passwd")
    with pytest.raises(Exception, match="LLM_BASE_URL"):
        load_settings(tmp_path / "none")


def test_a_document_with_too_many_pages_is_refused(client, monkeypatch):
    monkeypatch.setattr("agent_crew.library.MAX_PAGES", 1)
    writer, buffer = PdfWriter(), BytesIO()
    for _ in range(2):
        writer.add_blank_page(100, 100)
    writer.write(buffer)
    answer = client.post("/api/library?name=long.pdf", content=buffer.getvalue())
    assert answer.status_code == 422 and "limit" in answer.json()["error"]["en"]


def test_only_the_names_of_this_computer_are_accepted(client):
    assert client.get("/api/status", headers={"Host": "testserver"}).status_code == 400
