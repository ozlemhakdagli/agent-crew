"""What a proposal tells the user before a yes: its warnings, its sources and where it comes from."""

import json

from agent_crew.sources import Source

PAIR = Source("https://example.org/pair", "Pair programming", 2011, "Pairs made 15 percent fewer mistakes.")
REVIEW = Source("https://example.org/review", "Code review", 2014, "Reviews found 60 percent of the mistakes.")
DRAFT = "# Not\n\nİncelemeler hataların yüzde 60'ını buldu [2]."


def proposals(page):
    """In the order in which they were made."""
    return list(reversed(page.call("GET", "/approvals")))


def draft(page, text, *before):
    page.model.answers["Write the requested text"] = text
    chat = page.chat("Kod incelemesi üzerine not yaz", *before, ("quill", "Yaz"))
    return chat["messages"][-1], proposals(page)[-1]


def test_a_draft_carries_the_warnings_of_its_text(page):
    reply, item = draft(page, "# Not\n\nİncelemeler 4711 hata buldu.")
    assert "4711" in item["warnings"][0]["tr"] and item["warnings"] == reply["warnings"]


def test_a_draft_names_its_sources_and_no_others(page):
    page.found = [PAIR, REVIEW]
    _, item = draft(page, DRAFT, ("spyglass", "Bul"))
    assert item["warnings"] == [] and item["language"] == "tr"
    assert [(source["number"], source["title"]) for source in item["sources"]] == [(2, "Code review")]


def test_a_draft_says_when_it_was_not_reviewed(page):
    page.model.answers["Check the work against"] = ""
    _, item = draft(page, "# Not\n\nMetin.")
    assert [warning["en"] for warning in item["warnings"]] == ["The review could not be done; check the text yourself."]


def test_each_task_is_checked_on_its_own(page):
    tasks = [{"title": title, "due": "", "owner": "me"} for title in ("4711 davetiye bas", "Salonu ayarla")]
    page.model.answers["Break the work into"] = json.dumps(tasks)
    page.chat("Etkinliği planla", ("almanac", "Planla"))
    first, second = proposals(page)
    assert "4711" in first["warnings"][0]["tr"] and second["warnings"] == [] and second["sources"] == []


def test_what_a_meeting_proposes_is_checked_too(page):
    page.model.answers["Give out the work"] = '[{"agent": "quill", "task": "Duyuru yaz", "why": "gerek var"}]'
    page.model.answers["Write the requested text"] = "# Duyuru\n\n4711 kişi katıldı."
    page.model.answers["Name at most 2 decisions"] = '["Bütçe 8250 TL artırılsın mı?", "Duyuru gönderilsin mi?"]'
    page.call("POST", "/meetings", 202, topic="Duyuru", members=["quill", "lens"], language="en")
    page.wait()
    text, money, sending = proposals(page)
    assert "4711" in text["warnings"][0]["en"] and "8250" in money["warnings"][0]["en"]
    assert sending["warnings"] == [] and sending["language"] == "en"


def test_what_a_task_proposes_is_checked_too(page):
    page.model.answers["Write the requested text"] = "# Duyuru\n\n4711 kişi katıldı."
    task = page.call("POST", "/tasks", 201, title="Duyuru yaz", owner="quill")
    page.call("POST", f"/tasks/{task['id']}/run", 202, language="tr")
    page.wait()
    assert "4711" in proposals(page)[0]["warnings"][0]["tr"]
