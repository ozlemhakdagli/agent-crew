"""Word files for the minutes and the documents."""

from __future__ import annotations

import re
from io import BytesIO

from docx import Document

from .crew import CREW


def _clean(value):
    """Word files are XML, which has no place for control characters."""
    if isinstance(value, str):
        return re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", value)
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()}
    return [_clean(item) for item in value] if isinstance(value, list) else value


def _markdown(document, text: str) -> None:
    """The small part of Markdown that the agents use: headings, bullets, numbers and bold."""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if match := re.match(r"(#{1,6})\s+(.*)", line):
            document.add_heading(match[2].replace("**", ""), min(len(match[1]), 4))
            continue
        style = "List Bullet" if re.match(r"[-*•]\s", line) else "List Number" if re.match(r"\d+[.)]\s", line) else None
        paragraph = document.add_paragraph(style=style)
        for number, part in enumerate(re.split(r"\*\*", re.sub(r"^([-*•]|\d+[.)])\s+", "", line) if style else line)):
            paragraph.add_run(part).bold = number % 2 == 1


def _bytes(document) -> bytes:
    data = BytesIO()
    document.save(data)
    return data.getvalue()


def document_file(name: str, text: str) -> bytes:
    name, text = _clean(name), _clean(text)
    document = Document()
    if not text.lstrip().startswith("#"):
        document.add_heading(name, 1)
    _markdown(document, text)
    return _bytes(document)


def minutes_file(meeting: dict) -> bytes:
    meeting = _clean(meeting)
    language = meeting["language"]
    titles = {
        "tr": ("Toplantı tutanağı", "Gündem", "Görüşme", "Yapılan işler", "Kaynaklar", "Özet", "Kullanıcı", "Denetim"),
        "en": ("Minutes", "Agenda", "Discussion", "Work done", "Sources", "Summary", "User", "Checks"),
    }[language]
    document = Document()
    document.add_heading(f"{titles[0]}: {meeting['title']}", 1)
    document.add_paragraph(meeting["created"][:16].replace("T", " "))
    if meeting["summary"]:
        document.add_heading(titles[5], 2)
        _markdown(document, meeting["summary"])
        for warning in meeting.get("warnings", []):
            document.add_paragraph(f"{titles[7]}: {warning[language]}")
    document.add_heading(titles[1], 2)
    for item in meeting["agenda"]:
        document.add_paragraph(item, style="List Bullet")
    document.add_heading(titles[2], 2)
    for line in meeting["lines"]:
        paragraph = document.add_paragraph()
        name = titles[6] if line["agent"] == "user" else CREW[line["agent"]].name[language]
        paragraph.add_run(f"{name}: ").bold = True
        paragraph.add_run(line["text"].replace("**", ""))
    document.add_heading(titles[3], 2)
    for job in meeting["jobs"]:
        document.add_heading(f"{CREW[job['agent']].name[language]}: {job['task']}", 3)
        _markdown(document, job["result"])
        for warning in job["warnings"]:
            document.add_paragraph(f"{titles[7]}: {warning[language]}")
    if meeting["sources"]:
        document.add_heading(titles[4], 2)
        for source in meeting["sources"]:
            document.add_paragraph(f"[{source['number']}] {source['title']} ({source['year'] or '-'}). {source['url']}")
    return _bytes(document)
