"""The agents and their settings."""

from fastapi import APIRouter
from pydantic import BaseModel

from ..crew import CREW, SPEAKERS, TEAMS, WORKERS, settings_of
from ..messages import AppError, NotFound
from ..overview import crew_rows, last_week
from .common import App, text_of

router = APIRouter(prefix="/crew")


class AgentChange(BaseModel):
    active: bool = True
    note: text_of(500, 0) = ""


@router.get("")
def crew(app: App):
    agents = crew_rows(app.store, last_week())
    return {"teams": TEAMS, "agents": agents, "speakers": SPEAKERS, "workers": WORKERS}


@router.put("/{agent}")
def change_agent(app: App, agent: str, body: AgentChange):
    if agent not in CREW:
        raise NotFound("not_found")
    if CREW[agent].fixed and not body.active:
        raise AppError("always_active", name=CREW[agent].name)
    app.store.put("agent", agent, active=body.active, note=body.note)
    app.changed("crew")
    return settings_of(app.store, agent)
