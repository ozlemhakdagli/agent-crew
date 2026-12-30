"""The crew meets: agenda, discussion, assignment, work, closing. Every line is saved as soon as it is said."""

from __future__ import annotations

import re

from .approvals import propose
from .chat import USES
from .crew import CREW, WORKERS, active, find_agent
from .desk import Desk
from .llm import parse_objects, parse_strings

STAGES = ("agenda", "discussion", "assignment", "work", "closing")
AGENDA = (
    "You open a crew meeting. Choose at most 3 agenda items that fit the topic. "
    'Answer only with a JSON list of short strings: ["item", "item"].'
)
SPEAK = (
    "You are in a crew meeting. Your job in the crew: %s Say one new thing that only you would notice, and propose one "
    "concrete step you can do yourself. Two sentences. Do not greet, do not repeat what was said, do not claim that "
    "work is already done. Use the facts and their numbers when they help."
)
CRITIC = (
    "You are in a crew meeting and speak last. In two sentences name the weakest point of what was said and how to fix "
    "it. Do not greet."
)
ASSIGN = (
    "The discussion is over. Give out the work. The agents:\n%s\n"
    "Answer only with a JSON list of at most 3 objects: "
    '[{"agent": "short name", "task": "what exactly to do now", "why": "one short reason"}].'
)
DECIDE = (
    "Name at most 2 decisions that only the user can take: money, people, dates, sending something out. Answer only "
    "with a JSON list of short yes-or-no questions. Answer [] when there is none."
)
CLOSE = "Close the meeting. Summarise in 3 to 5 short bullet points: what was found, what was done, what is still open."


class Meeting:
    """Reads the record again before each write, because the user can add notes while the crew talks."""

    def __init__(self, desk: Desk, record: dict):
        self._desk = desk
        self._id = record["id"]
        self._topic = record["topic"]
        self._members = record["members"]
        self._heard = 0

    def _add(self, field: str, *items: dict) -> None:
        self._desk.store.append("meeting", self._id, field, *items)
        self._desk.run.announce("meeting")

    def _set(self, **changes) -> None:
        self._desk.store.update("meeting", self._id, **changes)
        self._desk.run.announce("meeting")

    def _said(self) -> str:
        lines = self._desk.store.get("meeting", self._id)["lines"]
        for line in lines[self._heard :]:
            if line["agent"] == "user":
                self._desk.support(line["text"])
        self._heard = len(lines)
        return "\n".join(
            f"{'User' if line['agent'] == 'user' else CREW[line['agent']].name[self._desk.language]}: {line['text']}"
            for line in lines
        )

    def hold(self) -> None:
        desk, topic = self._desk, self._topic
        subject = f"Topic: {topic}" if topic else "Topic: the most important open work in the situation below."
        opening = f"{subject}\n\n{desk.situation()}"

        self._set(stage="agenda")
        with desk.run.step("compass", desk.words("Gündemi belirliyor", "Setting the agenda")):
            agenda = parse_strings(desk.ask("compass", AGENDA, opening))[:3]
        agenda = agenda or [topic or desk.words("Açık işler", "Open work")]
        self._set(agenda=agenda, stage="discussion")
        plan = f"{opening}\n\nAgenda:\n" + "\n".join(f"- {item}" for item in agenda)
        if facts := desk.known(" ".join([topic, *agenda])):
            plan += f"\n\nFacts from the user's documents:\n<data>{facts}</data>"
            self._set(sources=desk.source_list())

        for member in self._members:
            with desk.run.step(member, desk.words("Toplantıda konuşuyor", "Speaking in the meeting")):
                ask = CRITIC if member == "lens" else SPEAK % CREW[member].does["en"]
                text = desk.ask(member, ask, f"{plan}\n\nSaid so far:\n<data>{self._said()}</data>")
            self._add("lines", {"agent": member, "text": text})

        self._set(stage="assignment")
        workers = [agent for agent in active(desk.store, WORKERS) if agent in self._members]
        jobs, seen = [], set()
        if workers:
            with desk.run.step("compass", desk.words("Görevleri dağıtıyor", "Giving out the work")) as step:
                crew = "\n".join(f"- {agent}: {USES[agent]}" for agent in workers)
                found = parse_objects(
                    desk.ask("compass", ASSIGN % crew, f"{plan}\n\nDiscussion:\n<data>{self._said()}</data>")
                )
                for item in found:
                    agent, task = find_agent(item.get("agent")), str(item.get("task") or "").strip()
                    if agent in workers and task and agent not in seen:
                        seen.add(agent)
                        job = {"agent": agent, "task": task[:300], "why": str(item.get("why") or "").strip()[:300]}
                        jobs.append({**job, "result": "", "warnings": []})
                jobs = jobs[:3]
                step["sent"] = [job["agent"] for job in jobs]
        self._set(jobs=jobs, stage="work")

        results, proposals = "", []
        for number, job in enumerate(jobs):
            outcome = desk.work(job["agent"], job["task"], f"Meeting:\n{self._said()}\n\n{results}")
            results += f"{CREW[job['agent']].name[desk.language]}: {outcome.text}\n\n"
            jobs[number] = {**job, "result": outcome.text, "warnings": desk.audit(outcome.text, outcome.cites)}
            proposals += outcome.proposals
            self._set(jobs=jobs, sources=desk.source_list())

        self._set(stage="closing")
        record = f"{plan}\n\nDiscussion:\n<data>{self._said()}</data>\n\nResults:\n<data>{results}</data>"
        with desk.run.step("compass", desk.words("Toplantıyı kapatıyor", "Closing the meeting")):
            questions = parse_strings(desk.ask("compass", DECIDE, record))[:2]
            summary = desk.ask("compass", CLOSE, record)
            points = [line for line in summary.splitlines() if re.match(r"\s*([-*•]|\d+[.)])\s", line)]
            summary = "\n".join(points) if len(points) > 1 else summary
        proposals += [
            {"kind": "decision", "agent": "compass", "title": question[:300], "language": desk.language}
            for question in questions
        ]
        approvals = propose(desk.store, desk.run.id, proposals)
        self._set(summary=summary, approvals=approvals, state="done")
