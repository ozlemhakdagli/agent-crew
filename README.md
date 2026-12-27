# Agent Crew

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![ci](https://img.shields.io/github/actions/workflow/status/ozlemhakdagli/agent-crew/ci.yml?branch=main&label=tests)](https://github.com/ozlemhakdagli/agent-crew/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

Eight named agents that chat with you, hold meetings, share out work and **ask before they act**. Runs on your own computer with a local model.

Small local models are private and free to run, but they make up numbers and sources and get sums wrong. Here the model only suggests: code does the sums and dates, checks the numbers and sources, and nothing is saved until you say yes.

<p align="center">
  <img src="assets/images/crew.png" alt="The crew map while an agent speaks in a meeting" width="100%" />
</p>
<p align="center"><sub>Screenshots show real runs with made-up sample data (a reading festival).</sub></p>

- **See who does what.** The map lights up while an agent works, and any job can be replayed step by step.
- **Nothing happens behind your back.** Agents propose tasks and documents; only your yes saves them.
- **Checks are code, not another opinion.** Sums, dates, source numbers and unsupported figures are checked without the model.
- **Private by default.** Documents and memory stay in one folder. Only the researcher's search query leaves the computer, to [OpenAlex](https://openalex.org).

The page is in Turkish and English.

## The crew

| Agent | How it works |
|---|---|
| Coordinator | Chooses who does the work, chairs meetings, brings results together |
| Researcher | Searches papers on OpenAlex and cites them |
| Archivist | Searches your PDF, TXT and MD files and the crew's memory |
| Analyst | The model sets up the sum, code works it out |
| Planner | Turns a goal into proposed tasks; code turns "in 3 days" into a date |
| Writer | Drafts texts from your documents and the others' findings |
| Reviewer | Reviews the work and can send it back once |
| Auditor | Code only: finds numbers without support and source numbers that do not exist |

In the themes with a scene the crew also has nicknames: the researcher is Spyglass at sea, Telescope in space and Crystal Ball at the wizard school. Office and Modern keep to the job titles, and so do the Word files.

You can take an agent off duty or leave it a note such as "keep it formal".

## Quick start

You need a local model server such as [LM Studio](https://lmstudio.ai) or [Ollama](https://ollama.com), and either Docker or Python 3.12.

**With Docker:**

```bash
docker compose up -d --build
```

**With Python:**

```bash
pip install -e .
python -m agent_crew
```

Then open http://localhost:8030. The two ways keep separate data: Docker in a volume, Python in the `data/` folder.

With LM Studio, load a model and start its server; no settings are needed. When the app runs in Docker, LM Studio must listen on an address the container can reach. On Linux with the default Docker network: `lms server start --bind 172.17.0.1`.

## Configuration

Every setting is optional. To change one, copy `.env.example` to `.env` and edit it. The file is not committed.

| Variable | Default | What it does |
| :--- | :--- | :--- |
| `LLM_BASE_URL` | `http://127.0.0.1:1234/v1` (Docker: `http://host.docker.internal:1234/v1`) | Address of an OpenAI-compatible server. Ollama uses port 11434. |
| `LLM_MODEL` | empty | Model name. LM Studio can leave it empty and use the loaded model; Ollama needs a name. |
| `LLM_API_KEY` | empty | Key for the model server, if it asks for one. |
| `LLM_TIMEOUT_SECONDS` | `120` | Seconds to wait for the model. |
| `LLM_REASONING_EFFORT` | `none` | How long the model thinks before each answer. Small models can think in circles; `default` leaves it to the server. |
| `MAX_ANSWER_TOKENS` | `4000` | Longest answer of the model. |
| `MAX_LLM_CALLS` | `30` | Model calls allowed for one chat message, task or meeting. |
| `TZ` | `UTC` | Docker only: your time zone, such as `Europe/Istanbul`, so that times and "today" are right. |
| `OPENALEX_API_KEY` | empty | Optional key that raises the daily search limit of OpenAlex. |

## A day with the crew

**Today** shows what is due, what waits for your decision and what the last meeting found.

<p align="center">
  <img src="assets/images/today.png" alt="The Today page" width="100%" />
</p>

**Chat** answers with the steps it took and the sources it used.

<p align="center">
  <img src="assets/images/chat.png" alt="An answer with its steps" width="100%" />
</p>

**Meetings** go through agenda, discussion, assignment, work and closing. You can speak up while the crew talks, stop it, and download the minutes as a Word file. Your yes or no to a question from the meeting goes into the memory, so the next meeting knows it.

<p align="center">
  <img src="assets/images/meeting.png" alt="A finished meeting" width="100%" />
</p>

**Deleting data:** Archive > Delete data removes the chats, meetings, tasks, documents or notes you select, with their traces in the work history. Agent settings stay.

**Ten themes:** Sea, Space, Forest, Office, Modern, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade. All but Office and Modern have a moving scene behind the map, drawn in code with characters of its own; it stands still if your system asks for reduced motion.

<p align="center">
  <img src="assets/images/themes.png" alt="Office, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade" width="100%" />
</p>

## How a message is handled

```mermaid
graph LR
  U[Message] --> P[Coordinator: plan]
  P -->|can answer alone| F[Answer]
  P --> W[Agents work, one after the other]
  W --> L{Reviewer: good enough?}
  L -->|no, once at most| W
  L -->|yes| F
  F --> S[Auditor: code checks]
  S --> A[Proposals wait for you]
```

The graph is built with [LangGraph](https://github.com/langchain-ai/langgraph). The model only suggests a plan. Code drops unknown agents and agents that are off duty, puts the writer last and leaves the analyst out when there is no number to work with.

Jobs run one at a time in the background, because a local model has one pair of hands. You can close the page; the work goes on.

## Does the coordinator choose well?

24 Turkish and English requests, each with the agent that should handle it ([requests.json](evaluation/requests.json)), three rounds with Gemma 3n E2B, a small model that runs on a laptop:

| Result | Three rounds of 24 |
|---|---|
| Exactly the right agent, nobody extra | 62 / 72 (86%) |
| Right agent included | 69 / 72 (96%) |
| Time to decide | 0.9 s |

The usual slip is one agent too many, which costs time but not the answer. One question, "who is in this crew?", went to the archivist instead of the coordinator.

The rules and the plan prompt were adjusted while looking at these same requests, so expect somewhat lower results on new ones. A longer, more detailed prompt did worse than the short one (18 against 22 of 24 in single rounds), which is why the rest is done with code.

```bash
python -m agent_crew.evaluate 3
```

## Limits

- **Small models write weak text.** In meetings they sometimes repeat each other or say that work is going on when nobody has started it. Read the results, not only the summary.
- **The auditor checks form, not truth.** It finds a number that appears nowhere, but not a wrong sentence without numbers.
- **One person, one computer.** There is no login, so the app only answers to pages opened on the same computer.

## Security

The app has no login, so it listens on this computer only and refuses requests from other websites. [The threat model](docs/threat-model.md) lists each risk, what is done about it and the test for it.

## Project layout

```
src/agent_crew/
  crew.py      who is in the crew
  chat.py      the graph behind a chat message
  meeting.py   the five stages of a meeting
  desk.py      what each agent can do, proposals and decisions
  checks.py    sums and audits, without the model
  runs.py      background jobs and live events
  store.py     one SQLite file
  wipe.py      deleting data, group by group
  web.py       the web service
  security.py  who may talk to the app, size limits, headers
  static/      the page: plain JavaScript, no build step
```

## Development

```bash
pip install -e ".[dev]"
pytest --cov
ruff check . && ruff format --check .
```

The tests use a stand-in model and need no server.

## License

[Apache 2.0](LICENSE)
