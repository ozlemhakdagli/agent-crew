"""Who is in the crew. Each agent does one real thing; the briefs are what the model is told."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .nicknames import NICKNAMES
from .store import Store

TEAMS = {
    "bridge": {"tr": "Yönetim", "en": "Lead"},
    "discovery": {"tr": "Keşif", "en": "Discovery"},
    "production": {"tr": "Üretim", "en": "Production"},
    "control": {"tr": "Denetim", "en": "Control"},
}


@dataclass(frozen=True)
class Agent:
    id: str
    name: dict[str, str]  # the job title: for the model, Word files and the plain themes
    task: dict[str, str]
    does: dict[str, str]
    team: str
    icon: str
    brief: str
    fixed: bool = False  # always on duty
    by_code: bool = False  # works without the model

    @property
    def names(self) -> dict[str, dict[str, str]]:
        """Nicknames for the themes with a scene."""
        return {theme: dict(zip(("tr", "en"), names[self.id], strict=True)) for theme, names in NICKNAMES.items()}


CREW = {
    agent.id: agent
    for agent in (
        Agent(
            "compass",
            {"tr": "Koordinatör", "en": "Coordinator"},
            {"tr": "İşi dağıtır", "en": "Hands out work"},
            {"tr": "İşi doğru ajana verir, sonuçları toplar.", "en": "Hands out the work and brings results together."},
            "bridge",
            "compass",
            "You are the captain. You are calm and brief. You decide what matters and who does it.",
            fixed=True,
        ),
        Agent(
            "spyglass",
            {"tr": "Araştırmacı", "en": "Researcher"},
            {"tr": "Makale arar", "en": "Finds papers"},
            {"tr": "OpenAlex'te akademik makale arar.", "en": "Searches academic papers on OpenAlex."},
            "discovery",
            "search",
            "You are the researcher. You look for evidence in academic papers and say what is not known.",
        ),
        Agent(
            "logbook",
            {"tr": "Arşivci", "en": "Archivist"},
            {"tr": "Belgelerde arar", "en": "Searches documents"},
            {"tr": "Senin belgelerinde ve hafızada arar.", "en": "Searches your documents and the memory."},
            "discovery",
            "books",
            "You are the archivist. You know the user's own documents and earlier decisions.",
        ),
        Agent(
            "quill",
            {"tr": "Yazar", "en": "Writer"},
            {"tr": "Taslak yazar", "en": "Drafts texts"},
            {"tr": "Taslak yazar; kaydetmeden önce sana sorar.", "en": "Writes drafts and asks before saving them."},
            "production",
            "pen",
            "You are the writer. You turn findings into clear, short text.",
        ),
        Agent(
            "almanac",
            {"tr": "Planlayıcı", "en": "Planner"},
            {"tr": "Görevlere böler", "en": "Breaks work into tasks"},
            {"tr": "İşi adımlara böler, görev önerir.", "en": "Breaks work into steps and proposes tasks."},
            "production",
            "calendar",
            "You are the planner. You think in steps, order and dates.",
        ),
        Agent(
            "divider",
            {"tr": "Hesap Uzmanı", "en": "Analyst"},
            {"tr": "Hesap yapar", "en": "Works out sums"},
            {"tr": "Hesabı kurar; sonucu kod hesaplar.", "en": "Sets up the sums; code works them out."},
            "production",
            "divider",
            "You are the calculator. You care about amounts, units and assumptions.",
        ),
        Agent(
            "lens",
            {"tr": "Değerlendirici", "en": "Reviewer"},
            {"tr": "Eksik arar", "en": "Looks for gaps"},
            {"tr": "Eksik arar, gerekirse geri gönderir.", "en": "Looks for gaps and sends work back if needed."},
            "control",
            "lens",
            "You are the critic. You ask what is missing, vague or unproven. You are fair and concrete.",
        ),
        Agent(
            "seal",
            {"tr": "Denetçi", "en": "Auditor"},
            {"tr": "Sayıları denetler", "en": "Checks the numbers"},
            {
                "tr": "Sayıları ve kaynak numaralarını kodla denetler.",
                "en": "Checks numbers and source numbers with code.",
            },
            "control",
            "seal",
            "",
            fixed=True,
            by_code=True,
        ),
    )
}

WORKERS = ("spyglass", "logbook", "divider", "almanac", "quill")  # in working order: find, count, plan, write
SPEAKERS = (*WORKERS, "lens")  # can sit in a meeting; the coordinator always chairs


def _plain(text: str) -> str:
    return text.replace("İ", "i").replace("I", "i").lower().replace("ı", "i").strip()


def find_agent(text: object) -> str:
    """The agent a model or a user means, by id, job title or nickname. An unknown name gives an empty string."""
    said = _plain(str(text or ""))
    for agent in CREW.values():
        nicknames = [name for theme in agent.names.values() for name in theme.values()]
        for name in (agent.id, *agent.name.values(), *nicknames):
            if re.match(rf"{re.escape(_plain(name))}\b", said):
                return agent.id
    return ""


def as_dict(agent: Agent) -> dict:
    return {key: value for key, value in asdict(agent).items() if key != "brief"} | {"names": agent.names}


def settings_of(store: Store, agent: str) -> dict:
    saved = store.find("agent", agent) or {}
    return {"active": saved.get("active", True), "note": saved.get("note", "")}


def active(store: Store, agents: tuple[str, ...]) -> list[str]:
    return [agent for agent in agents if CREW[agent].fixed or settings_of(store, agent)["active"]]
