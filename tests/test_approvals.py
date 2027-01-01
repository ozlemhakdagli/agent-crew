"""What a proposal tells the user before a yes: its warnings, its sources and where it comes from."""

import json

from agent_crew.sources import Source

PAIR = Source("https://example.org/pair", "Pair programming", 2011, "Pairs made 15 percent fewer mistakes.")
REVIEW = Source("https://example.org/review", "Code review", 2014, "Reviews found 60 percent of the mistakes.")
DRAFT = "# Not\n\nİncelemeler hataların yüzde 60'ını buldu [2]."


def proposals(page):
    return page.call("GET", "/approvals")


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


def test_a_meeting_does_not_ask_about_what_it_proposes_anyway(page):
    page.model.answers["Give out the work"] = '[{"agent": "quill", "task": "Duyuru yaz", "why": "gerek var"}]'
    page.call("POST", "/meetings", 202, topic="Duyuru", members=["quill", "lens"], language="tr")
    page.wait()
    questions, summary = (page.model.asked(key)[0] for key in ("Name at most 2 decisions", "Close the meeting"))
    assert "# Duyuru" in summary and "# Duyuru" not in questions
    assert "En zayıf nokta ölçüm." in questions and "En zayıf nokta ölçüm." in summary


def test_what_a_task_proposes_is_checked_too(page):
    page.model.answers["Write the requested text"] = "# Duyuru\n\n4711 kişi katıldı."
    task = page.call("POST", "/tasks", 201, title="Duyuru yaz", owner="quill")
    page.call("POST", f"/tasks/{task['id']}/run", 202, language="tr")
    page.wait()
    assert "4711" in proposals(page)[0]["warnings"][0]["tr"]


def old_proposal(page):
    """As 0.4.0 kept it, from a run that is gone."""
    fields = {"kind": "task", "agent": "almanac", "title": "Eski öneri", "due": "", "owner": "me"}
    return page.app.state.services.store.add("approval", state="waiting", run="gone", **fields)["id"]


def test_a_proposal_says_which_chat_it_comes_from(page):
    chat = page.chat("Etkinliği planla", ("almanac", "Planla"))
    origin = {"kind": "chat", "id": chat["id"], "title": "Etkinliği planla"}
    assert [item["origin"] for item in proposals(page)] == [origin, origin]
    assert page.call("GET", "/today")["waiting"][0]["origin"] == origin


def test_a_proposal_says_which_meeting_or_task_it_comes_from(page):
    meeting = page.call("POST", "/meetings", 202, topic="Su", members=["spyglass", "lens"], language="tr")["meeting"]
    page.wait()
    task = page.call("POST", "/tasks", 201, title="Duyuru yaz", owner="quill")["id"]
    page.call("POST", f"/tasks/{task}/run", 202, language="tr")
    page.wait()
    assert [item["origin"] for item in proposals(page)] == [
        {"kind": "task", "id": task, "title": "Duyuru yaz"},
        {"kind": "meeting", "id": meeting, "title": "Su"},
    ]


def test_the_latest_work_comes_first_but_a_plan_keeps_its_order(page):
    page.chat("Duyuru yaz", ("quill", "Yaz"))
    page.chat("Etkinliği planla", ("almanac", "Planla"))
    for shown in (proposals(page), page.call("GET", "/today")["waiting"]):
        assert [item["title"] for item in shown] == ["Vana seç", "Tara", "Duyuru"]


def test_a_proposal_outlives_its_chat(page):
    chat = page.chat("Etkinliği planla", ("almanac", "Planla"))["id"]
    page.call("DELETE", f"/chats/{chat}", 204)
    first = proposals(page)[0]
    assert first["origin"] is None
    page.call("POST", f"/approvals/{first['id']}", accept=True)
    assert [task["title"] for task in page.call("GET", "/tasks")] == [first["title"]]


def test_a_proposal_from_an_older_version_still_works(page):
    item = old_proposal(page)
    assert proposals(page)[0]["origin"] is None
    page.call("POST", f"/approvals/{item}", accept=True)
    assert [task["title"] for task in page.call("GET", "/tasks")] == ["Eski öneri"]


def saved_text(page):
    return page.call("GET", f"/library/{page.call('GET', '/library')[0]['id']}")["text"]


def test_a_saved_draft_keeps_the_list_of_its_sources(page):
    page.found = [PAIR, REVIEW]
    _, item = draft(page, DRAFT, ("spyglass", "Bul"))
    page.call("POST", f"/approvals/{item['id']}", accept=True)
    assert saved_text(page) == f"{DRAFT}\n\n## Kaynaklar\n\n- [2] Code review (2014). https://example.org/review"


def test_only_the_sources_left_after_an_edit_are_saved(page):
    page.found = [PAIR, REVIEW]
    _, item = draft(page, f"{DRAFT} Eşli çalışmak da işe yaradı [1].", ("spyglass", "Bul"))
    edited = "# Not\n\nEşli çalışmak işe yaradı [1]. Bunu ben ekledim [9]."
    page.call("POST", f"/approvals/{item['id']}", accept=True, text=edited)
    assert saved_text(page) == f"{edited}\n\n## Kaynaklar\n\n- [1] Pair programming (2011). https://example.org/pair"


def test_a_draft_without_sources_is_saved_as_it_is(page):
    _, item = draft(page, "# Not\n\nMetin.")
    page.call("POST", f"/approvals/{item['id']}", accept=True)
    assert saved_text(page) == "# Not\n\nMetin."


def test_the_users_own_document_is_named_without_an_address(page):
    page.client.post("/api/library?name=plan.txt", content="Sürüm belgesi: 9 Mart.".encode())
    page.model.answers["Write the requested text"] = "# Not\n\nSürüm 9 Mart'ta [1]."
    page.model.plan = [{"agent": "quill", "task": "Write"}]
    page.call("POST", "/chats/messages", 202, text="Write a note on the release", language="en")
    page.wait()
    item = proposals(page)[0]
    page.call("POST", f"/approvals/{item['id']}", accept=True)
    assert saved_text(page).endswith("\n\n## Sources\n\n- [1] plan.txt.")


def test_the_numbers_inside_a_saved_draft_are_not_taken_for_new_sources(page):
    page.found = [PAIR, REVIEW]
    _, item = draft(page, DRAFT, ("spyglass", "Bul"))
    page.call("POST", f"/approvals/{item['id']}", accept=True)
    page.model.answers["Write search words"] = "incelemeler"
    page.chat("Notta ne yazıyordu?", ("logbook", "Bak"))
    material = page.model.asked("Do the task.")[-1]
    assert "[1] Not.md" in material and "yüzde 60'ını buldu (b)." in material and "[2]" not in material


def test_source_numbers_in_the_memory_are_not_taken_for_new_sources(page):
    page.call("POST", "/memory", 201, text="İncelemeler işe yarıyor [2, 3]. Haftada bir yapılır.")
    page.chat("Ne biliyoruz?", ("logbook", "Bak"))
    page.chat("Selam")
    for key in ("Do the task.", "Answer the user directly"):
        assert "İncelemeler işe yarıyor. Haftada bir yapılır." in page.model.asked(key)[-1]
