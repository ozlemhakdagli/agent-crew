"""The crew meets: agenda, discussion, assignment, work, closing. Every line is saved as soon as it is said."""

from __future__ import annotations

import re

from .approvals import propose
from .chat import USES
from .crew import CREW, WORKERS, active, find_agent
from .desk import Desk
from .llm import parse_objects, parse_strings

MAX_JOBS = 3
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
    "Name at most 2 decisions that the discussion left to the user: money, people, dates, sending something out. Write "
    'each one as a yes-or-no question that names the choice itself, such as "Should we move the release to March 16?", '
    "and never ask whether something is done. Answer only with a JSON list of strings. Answer [] when nothing was left "
    "open."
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
        plan = self._open()
        self._discuss(plan)
        jobs = self._assign(plan)
        results, proposals = self._do(jobs)
        self._close(f"{plan}\n\n{self._discussion()}", results, proposals)

    def _discussion(self) -> str:
        return f"Discussion:\n<data>{self._said()}</data>"

    def _open(self) -> str:
        """Set the agenda. The answer is what everybody at the table knows."""
        desk, topic = self._desk, self._topic
        self._set(stage="agenda")
        subject = topic or "the most important open work in the situation below."
        opening = f"Topic: {subject}\n\n{desk.situation()}"
        with desk.run.step("compass", desk.words("Gündemi belirliyor", "Setting the agenda")):
            agenda = parse_strings(desk.ask("compass", AGENDA, opening))[:3]
        agenda = agenda or [topic or desk.words("Açık işler", "Open work")]
        self._set(agenda=agenda)
        plan = f"{opening}\n\nAgenda:\n" + "\n".join(f"- {item}" for item in agenda)
        if facts := desk.known("\n".join([topic, *agenda]).strip()):
            plan += f"\n\nFacts from the user's documents:\n<data>{facts}</data>"
            self._set(sources=desk.source_list())
        return plan

    def _discuss(self, plan: str) -> None:
        desk = self._desk
        self._set(stage="discussion")
        for member in self._members:
            with desk.run.step(member, desk.words("Toplantıda konuşuyor", "Speaking in the meeting")):
                ask = CRITIC if member == "lens" else SPEAK % CREW[member].does["en"]
                text = desk.ask(member, ask, f"{plan}\n\nSaid so far:\n<data>{self._said()}</data>")
            self._add("lines", {"agent": member, "text": text})

    def _assign(self, plan: str) -> list[dict]:
        """The coordinator's list, cleaned by code: agents at the table only and each at most once."""
        desk = self._desk
        self._set(stage="assignment")
        workers = [agent for agent in active(desk.store, WORKERS) if agent in self._members]
        jobs: dict[str, dict] = {}
        if workers:
            crew = "\n".join(f"- {agent}: {USES[agent]}" for agent in workers)
            with desk.run.step("compass", desk.words("Görevleri dağıtıyor", "Giving out the work")) as step:
                answer = desk.ask("compass", ASSIGN % crew, f"{plan}\n\n{self._discussion()}")
                for item in parse_objects(answer):
                    agent, task = find_agent(item.get("agent")), str(item.get("task") or "").strip()
                    if agent in workers and task and agent not in jobs and len(jobs) < MAX_JOBS:
                        why = str(item.get("why") or "").strip()[:300]
                        jobs[agent] = {"agent": agent, "task": task[:300], "why": why, "result": "", "warnings": []}
                step["sent"] = list(jobs)
        return list(jobs.values())

    def _do(self, jobs: list[dict]) -> tuple[str, list[dict]]:
        """The agents do their jobs one after the other; each sees the results of those before."""
        desk = self._desk
        self._set(jobs=jobs, stage="work")
        results, proposals = "", []
        for job in jobs:
            outcome = desk.work(job["agent"], job["task"], f"Meeting:\n{self._said()}\n\n{results}")
            job |= {"result": outcome.text, "warnings": desk.audit(outcome.text, outcome.cites)}
            results += f"{CREW[job['agent']].name[desk.language]}: {outcome.text}\n\n"
            proposals += desk.checked(outcome.proposals, job["warnings"])
            self._set(jobs=jobs, sources=desk.source_list())
        return results, proposals

    def _close(self, talk: str, results: str, proposals: list[dict]) -> None:
        desk = self._desk
        self._set(stage="closing")
        with desk.run.step("compass", desk.words("Toplantıyı kapatıyor", "Closing the meeting")):
            # Without the results: their drafts and tasks have cards of their own, and the model would ask about them.
            questions = parse_strings(desk.ask("compass", DECIDE, talk))[:2]
            summary = desk.ask("compass", CLOSE, f"{talk}\n\nResults:\n<data>{results}</data>")
        points = [line for line in summary.splitlines() if re.match(r"\s*([-*•]|\d+[.)])\s", line)]
        decisions = [{"kind": "decision", "agent": "compass", "title": question[:300]} for question in questions]
        summary = "\n".join(points) if len(points) > 1 else summary
        self._set(
            summary=summary,
            warnings=desk.audit(summary, cites=False),
            approvals=propose(desk.store, desk.run.id, [*proposals, *desk.checked(decisions, [])]),
            state="done",
        )
