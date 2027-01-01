"""The planner: tasks with days that fit, from the request and from the user's documents."""

import json
from datetime import date, timedelta

import pytest

TODAY = date.today()
SOON = str(TODAY + timedelta(days=10))


def plan(page, *tasks, request="Sürümü görevlere böl"):
    page.model.answers["Break the work into"] = json.dumps({"deadline": SOON, "tasks": tasks})
    page.chat(request, ("almanac", "Planla"))
    return list(reversed(page.call("GET", "/approvals")))


def instructions(page, key):
    return next(system for system, _ in page.model.seen if key in system)


def test_the_planner_names_the_day(page):
    item = plan(page, {"title": "Metni yaz", "due": SOON, "owner": "me"})[0]
    assert (item["title"], item["due"], item["owner"]) == ("Metni yaz", SOON, "me")


@pytest.mark.parametrize(
    "due", [str(TODAY - timedelta(days=1)), str(TODAY + timedelta(days=400)), "2027-02-30", "soon", None, 5]
)
def test_a_day_that_cannot_be_right_is_left_open(page, due):
    assert plan(page, {"title": "Metni yaz", "due": due, "owner": "me"})[0]["due"] == ""


def test_who_plans_writes_or_reads_knows_what_day_it_is(page):
    page.client.post("/api/library?name=plan.txt", content=b"Plan belgesi")
    page.chat("Gelecek cuma için hazırla", ("logbook", "Bak"), ("almanac", "Planla"), ("quill", "Yaz"))
    for key in ("Do the task.", "Break the work into", "Write the requested text"):
        assert f"Today is {TODAY:%A, %Y-%m-%d}." in instructions(page, key)


def test_the_planner_reads_the_documents_and_the_memory(page):
    page.client.post("/api/library?name=plan.txt", content="Sürüm 9 Mart'ta çıkıyor.".encode())
    page.call("POST", "/memory", 201, text="Cuma günleri yayın yapılmaz")
    page.model.answers["Write search words"] = "sürüm release"
    plan(page, {"title": "Hazırla", "due": SOON, "owner": "me"})
    material = page.model.asked("Break the work into")[0]
    assert "9 Mart" in material and "Cuma günleri yayın yapılmaz" in material


def test_without_documents_or_notes_there_is_no_empty_material(page):
    """An empty block made the model answer that it was given nothing to work with."""
    page.chat("Duyuru yaz ve planla", ("almanac", "Planla"), ("quill", "Yaz"))
    assert "Sources:" not in page.model.asked("Break the work into")[0]
    assert "Sources:" not in page.model.asked("Write the requested text")[0]


def test_the_planner_knows_what_each_agent_can_do(page):
    page.call("PUT", "/crew/spyglass", active=False, note="")
    page.chat("Planla", ("almanac", "Planla"))
    asked = instructions(page, "Break the work into")
    assert "logbook: " in asked and "spyglass: " not in asked
    assert "outside this app" in asked


@pytest.mark.parametrize(
    ("request_text", "warned"), [("Gelecek cuma kapalıyız, duyur", False), ("Ofis kapalı, duyur", True)]
)
def test_a_date_that_was_asked_for_by_its_weekday_is_no_made_up_number(page, request_text, warned):
    friday = TODAY + timedelta(days=(4 - TODAY.weekday() - 1) % 7 + 1)
    page.model.answers["Write the requested text"] = f"# Duyuru\n\nOfis {friday:%Y-%m-%d} günü kapalı."
    reply = page.chat(request_text, ("quill", "Yaz"))["messages"][-1]
    assert bool(reply["warnings"]) == warned
