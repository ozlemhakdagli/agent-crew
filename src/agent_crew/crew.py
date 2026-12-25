"""Who is in the crew. Each agent does one real thing; the briefs are what the model is told."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

TEAMS = {
    "bridge": {"tr": "Köprü", "en": "Bridge"},
    "discovery": {"tr": "Keşif", "en": "Discovery"},
    "production": {"tr": "Üretim", "en": "Production"},
    "control": {"tr": "Denetim", "en": "Control"},
}


@dataclass(frozen=True)
class Agent:
    id: str
    name: dict[str, str]
    role: dict[str, str]
    does: dict[str, str]
    team: str
    icon: str
    brief: str
    fixed: bool = False  # always on duty
    by_code: bool = False  # works without the model


CREW = {
    agent.id: agent
    for agent in (
        Agent(
            "compass",
            {"tr": "Pusula", "en": "Compass"},
            {"tr": "Kaptan", "en": "Captain"},
            {"tr": "İşi doğru ajana verir, sonuçları toplar.", "en": "Hands out the work and brings results together."},
            "bridge",
            "compass",
            "You are the captain. You are calm and brief. You decide what matters and who does it.",
            fixed=True,
        ),
        Agent(
            "spyglass",
            {"tr": "Dürbün", "en": "Spyglass"},
            {"tr": "Araştırmacı", "en": "Researcher"},
            {"tr": "OpenAlex'te akademik makale arar.", "en": "Searches academic papers on OpenAlex."},
            "discovery",
            "search",
            "You are the researcher. You look for evidence in academic papers and say what is not known.",
        ),
        Agent(
            "logbook",
            {"tr": "Defter", "en": "Logbook"},
            {"tr": "Arşivci", "en": "Archivist"},
            {"tr": "Senin belgelerinde ve hafızada arar.", "en": "Searches your documents and the memory."},
            "discovery",
            "books",
            "You are the archivist. You know the user's own documents and earlier decisions.",
        ),
        Agent(
            "quill",
            {"tr": "Kalem", "en": "Quill"},
            {"tr": "Yazar", "en": "Writer"},
            {"tr": "Taslak yazar; kaydetmeden önce sana sorar.", "en": "Writes drafts and asks before saving them."},
            "production",
            "pen",
            "You are the writer. You turn findings into clear, short text.",
        ),
        Agent(
            "almanac",
            {"tr": "Ajanda", "en": "Almanac"},
            {"tr": "Planlayıcı", "en": "Planner"},
            {"tr": "İşi adımlara böler, görev önerir.", "en": "Breaks work into steps and proposes tasks."},
            "production",
            "calendar",
            "You are the planner. You think in steps, order and dates.",
        ),
        Agent(
            "divider",
            {"tr": "Pergel", "en": "Divider"},
            {"tr": "Hesapçı", "en": "Calculator"},
            {"tr": "Hesabı kurar; sonucu kod hesaplar.", "en": "Sets up the sums; code works them out."},
            "production",
            "divider",
            "You are the calculator. You care about amounts, units and assumptions.",
        ),
        Agent(
            "lens",
            {"tr": "Mercek", "en": "Lens"},
            {"tr": "Eleştirmen", "en": "Critic"},
            {"tr": "Eksik arar, gerekirse geri gönderir.", "en": "Looks for gaps and sends work back if needed."},
            "control",
            "lens",
            "You are the critic. You ask what is missing, vague or unproven. You are fair and concrete.",
        ),
        Agent(
            "seal",
            {"tr": "Mühür", "en": "Seal"},
            {"tr": "Denetçi", "en": "Auditor"},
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
SPEAKERS = (*WORKERS, "lens")  # can sit in a meeting; the captain always chairs


def _plain(text: str) -> str:
    return text.replace("İ", "i").replace("I", "i").lower().replace("ı", "i").strip()


def find_agent(text: object) -> str:
    """The agent a model means, whether it wrote the id or a name. An unknown name gives an empty string."""
    first = re.match(r"\w+", _plain(str(text or "")))
    if first:
        for agent in CREW.values():
            if first[0] in (agent.id, *map(_plain, agent.name.values())):
                return agent.id
    return ""


def as_dict(agent: Agent) -> dict:
    return {key: value for key, value in asdict(agent).items() if key != "brief"}
