# Agent Crew

Eight named agents that chat with you, hold meetings, share out work and **ask before they act**. Runs on your own computer with a local model.

![The crew map while an agent speaks in a meeting](assets/images/crew.png)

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

You need Python 3.12 and a local model server such as [LM Studio](https://lmstudio.ai) or [Ollama](https://ollama.com).

```bash
pip install -e .
python -m agent_crew        # then open http://localhost:8030
```

With LM Studio, load a model and start its server; no settings are needed. For Ollama, copy `.env.example` to `.env` and set `LLM_BASE_URL` and `LLM_MODEL`. With Docker: `docker compose up --build`.

## A day with the crew

**Today** shows what is due, what waits for your decision and what the last meeting found.

![The Today page](assets/images/today.png)

**Chat** answers with the steps it took and the sources it used.

![An answer with its steps](assets/images/chat.png)

**Meetings** go through agenda, discussion, assignment, work and closing. You can speak up while the crew talks, stop it, and download the minutes as a Word file. Your yes or no to a question from the meeting goes into the memory, so the next meeting knows it.

![A finished meeting](assets/images/meeting.png)

**Ten themes:** Sea, Space, Forest, Office, Modern, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade. All but Office and Modern have a moving scene behind the map, drawn in code with characters of its own; it stands still if your system asks for reduced motion.

![Office, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade](assets/images/themes.png)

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

The usual slip is one agent too many, which costs time but not the answer. One question, "who is in this crew?", went to the archivist instead of the captain.

The rules and the plan prompt were adjusted while looking at these same requests, so expect somewhat lower results on new ones. A longer, more detailed prompt did worse than the short one (18 against 22 of 24 in single rounds), which is why the rest is done with code.

```bash
python -m agent_crew.evaluate 3
```

## Limits

- **Small models write weak text.** In meetings they sometimes repeat each other or say that work is going on when nobody has started it. Read the results, not only the summary.
- **Seal checks form, not truth.** It finds a number that appears nowhere, but not a wrong sentence without numbers.
- **One person, one computer.** There is no login, so the app only answers to pages opened on the same computer.
- The sample data in the pictures (a reading festival) is made up. The pictures show real runs.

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
