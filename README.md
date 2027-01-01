# Agent Crew

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![tests](https://img.shields.io/github/actions/workflow/status/ozlemhakdagli/agent-crew/ci.yml?branch=main&label=tests)](https://github.com/ozlemhakdagli/agent-crew/actions/workflows/ci.yml)
![Python 3.12 or newer](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

**Local agents draft, code checks the numbers, you decide.**

A crew of eight AI agents for one person. You write a job in a web page, a coordinator gives it to the right agents, and its drafts, tasks and decisions wait for your approval. It runs on your own computer with a local language model. The interface is available in English and Turkish.

<p align="center">
  <img src="assets/images/demo.gif" alt="A request, the agents at work, a draft with a number that the documents do not hold, the edit and the yes that saves it" width="100%" />
</p>
<p align="center"><sub>A real run of a local model on made-up notes. Only the waiting is played faster.</sub></p>

<p align="center">
  <img src="assets/images/crew.png" alt="The crew map while an agent works" width="49%" />
  <img src="assets/images/chat.png" alt="An answer with its source and the steps behind it" width="49%" />
</p>
<p align="center">
  <img src="assets/images/today.png" alt="Today page with tasks, a waiting proposal and the last meeting" width="49%" />
  <img src="assets/images/meeting.png" alt="A finished meeting with its summary" width="49%" />
</p>

## Features

- Chat: write a job and see which agent did what, with the sources it used. They stay with the text when you ask to turn an answer into a report
- Meetings: the crew discusses a topic, shares out the work and writes the minutes, which you can download as a Word file
- Approvals: tasks, documents and decisions wait for your yes or no, each with its warnings, its sources and a link to where it comes from. An approved draft is saved with the list of its sources
- Tasks with a due date, done by you or by an agent
- Documents: search in your own PDF, TXT and MD files
- Memory: short facts and decisions that the crew keeps in mind
- Live map of who is working, and a replay of the last job
- Work done by code, not by the model: sums, days between dates, a date some weeks before another one, hours between clock times, due dates, and the check for numbers and source numbers without support
- Delete data by group: chats, meetings, tasks, documents or memory
- Ten themes

## The crew

| Agent | What it does |
| :--- | :--- |
| Coordinator | Gives out the work, chairs meetings and brings the results together |
| Researcher | Searches academic papers on [OpenAlex](https://openalex.org) and cites them |
| Archivist | Searches your documents and the memory |
| Analyst | Sets up a sum, with numbers and dates from the request or your documents; code works it out |
| Planner | Splits a goal into tasks with dates, with the help of your documents |
| Writer | Drafts texts from your documents and the other agents' findings |
| Reviewer | Looks for gaps and can send the work back once |
| Auditor | Checks numbers and source numbers with code, without the model |

You can take an agent off duty, or leave it a note such as "keep it formal". The coordinator and the auditor are always on duty.

## Quick start

Requirements: Docker with Compose, and a local model server such as [LM Studio](https://lmstudio.ai) or [Ollama](https://ollama.com).

1. Start the model server and load a model. For LM Studio, see [Local model](#local-model) below.

2. Start the app from the project directory. With LM Studio no configuration is needed:

   ```bash
   docker compose up -d --build
   ```

3. Open http://localhost:8030 in your browser.

## Local model

The app works with any server that speaks the OpenAI API. The tested model is `google/gemma-4-12b-qat` in LM Studio.

- **LM Studio** must listen on an address the container can reach. On Linux with the default Docker network: `lms server start --bind 172.17.0.1`. The app uses the model that is loaded.
- **Ollama:** set `LLM_BASE_URL=http://host.docker.internal:11434/v1` and `LLM_MODEL` in `.env`. It must also listen on an address the container can reach.

The dot in the side menu shows whether the model server answers.

## Configuration

Settings are read from `.env`. Copy `.env.example` to `.env` and edit it. The file is not committed.

| Variable | Default | What it does |
| :--- | :--- | :--- |
| `LLM_BASE_URL` | `http://host.docker.internal:1234/v1` | Address of the model server. Without Docker the default is `http://127.0.0.1:1234/v1`. |
| `LLM_MODEL` | empty | Model to request. Empty means the model currently loaded in LM Studio. |
| `LLM_API_KEY` | empty | Key for the model server, if it asks for one. |
| `LLM_TIMEOUT_SECONDS` | `120` | Seconds to wait for an answer. |
| `LLM_REASONING_EFFORT` | `none` | How long the model thinks before each answer. Small models can think in circles; `default` leaves it to the server. |
| `MAX_ANSWER_TOKENS` | `4000` | Longest answer of the model. |
| `MAX_LLM_CALLS` | `30` | Model calls allowed for one message, task or meeting. |
| `TZ` | `UTC` | Your time zone in Docker, such as `Europe/Istanbul`. |
| `OPENALEX_API_KEY` | empty | Optional key that raises the daily search limit of OpenAlex. |

## Themes

Ten themes: Sea, Space, Forest, Office, Modern, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade. In all but Office and Modern the agents have nicknames, and the map has a moving scene. The scene stands still if your system asks for reduced motion.

<p align="center">
  <img src="assets/images/themes.png" alt="Sea, Wizard School, Cat and Bird, Pink Detective, Comic Book and Arcade themes" width="100%" />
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

The steps are a [LangGraph](https://github.com/langchain-ai/langgraph) graph. The model suggests a plan and code cleans it: unknown agents are dropped, the writer comes last, and the analyst is left out when there is neither a number nor a document. Jobs run one at a time in the background, so you can close the page.

### Does the right agent get the work?

[evaluation/requests.json](evaluation/requests.json) holds 100 requests in Turkish and English, each with the agents that should do it. 12 of them need two or three agents, and 18 should be answered by the coordinator alone. One round with Gemma 4 12B and the three [documents](evaluation/documents) of the next section in the library:

| Result | 63 requests used to improve the prompt | 37 requests held out |
| :--- | :--- | :--- |
| Exactly the right agents | 60 / 63 | 35 / 37 |
| Right agents included | 61 / 63 | 36 / 37 |

The held-out requests say more about new ones: nobody looked at which of them failed while the prompt was changed. 35 of 37 can mean anything from 82% to 99%. The same author wrote the requests and the prompt, so real requests can still be harder.

A plan took 0.7 s on an RTX 3080 Ti, and 10.8 s on a CPU with an earlier version. Run it again, with the model server on this computer, with `python -m agent_crew.evaluate`. A number after it repeats the round, because answers vary a little. It lists the requests of the first column and only counts those held out.

### Are the answers complete, and does a crew help?

[evaluation/answers.json](evaluation/answers.json) holds 54 questions in Turkish and English about three made-up [documents](evaluation/documents). The facts that a good answer holds were written by hand, and code looks for them. The same model, Gemma 4 12B on an RTX 3080 Ti, answered them in three ways, one round each:

| Result | The crew | One agent, same search | One agent, all documents in the prompt |
| :--- | :--- | :--- | :--- |
| Every expected fact in the answer | 30 / 30 | 30 / 30 | 30 / 30 |
| Says that the documents do not answer | 8 / 8 | 8 / 8 | 8 / 8 |
| Right result when a sum or a text is needed too | 16 / 16 | 13 / 16 | 12 / 16 |
| Average time for a question of the first two rows | 3.5 s | 1.7 s | 1.9 s |
| Model calls for the same | 4.2 | 2 | 1 |

**On questions about documents the crew is not better than one agent, and it takes twice as long.** It did better on questions that need a sum or the days between two dates, because there code does the arithmetic instead of the model. What else the crew adds is not measured here: tasks, proposals that wait for your yes, meetings and a record of who did what. Putting everything into the prompt works only while the documents are short, as these are.

The numbers are small: 30 of 30 can mean anything from 89% to 100%, and 16 of 16 from 81% to 100%. Answers vary between rounds: an earlier round found 29 of 30. The search and the analyst were improved with these questions, so expect lower results on your own files.

The auditor was measured on the crew's answers to the first 30 questions. Code made each number of two or more digits wrong by one, and the auditor noticed 44 of 60. It misses a wrong number that stands somewhere else in the material.

Run it with `python -m agent_crew.evaluate_answers`, and add `one` or `all` for the other two columns. It also saves every answer, because code can find a fact but cannot judge a sentence.

### Do the cited papers say it?

The researcher answered ten questions in Turkish and English with papers from OpenAlex. A larger AI model, not a person, then compared every sentence that has a source number with the abstract of that source:

| Sentences with a source | 85 |
| :--- | :--- |
| The abstract says it | 78 |
| Says more than the abstract, or leaves out a condition | 5 |
| Wrong | 2 |

Two more questions were about things that do not exist. Both times the answer was that the papers do not say it.

So open the source before you use a sentence; its link is below the answer. The crew cannot find these errors by itself: in a test, the model noticed sentences that were turned round on purpose, but none of its own mistakes.

## Limitations

- Small models write weak text and repeat each other in meetings. Read the results, not only the summary.
- The crew cannot see news, weather or prices. It searches only your documents and academic papers.
- The researcher reads the abstracts of papers, not the whole text.
- Asked for a longer text than the sources can fill, the writer adds general sentences that no source supports. No check notices them.
- Code works out a sum or a date only when the coordinator asks the analyst. Sometimes another agent does it in its head, and then a date can be a day off without a warning.
- The auditor finds a number that the material never mentions. It does not notice a number from the material in the wrong place, a wrong single digit outside a date like 2027-02-05, or a wrong sentence without numbers.
- One person, one computer: there is no login.

## Related work

- [Single-Agent LLMs Outperform Multi-Agent Systems on Multi-Hop Reasoning Under Equal Thinking Token Budgets](https://arxiv.org/abs/2604.02460) (Tran and Kiela, 2026): one agent matches or beats several when both may think equally long. The comparison above points the same way for questions about documents. The roles here are for work that you can follow and check, not for better answers.
- [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) (Cemri et al., 2025): 14 kinds of failure in three groups, one of them the checking of the result. Here a part of that check is code instead of one more model.
- [Plan-Then-Execute](https://arxiv.org/abs/2502.01390) (He et al., 2025): in a study with 248 people, agents "can work well when a high-quality plan and necessary user involvement in execution are available".
- [Magentic-UI](https://arxiv.org/abs/2507.22358) (Mozannar et al., 2025): an open-source interface with six ways to involve a person in the work of agents, such as co-planning and action guards. The approvals here are a small version of that idea.

## Repository contents

| Path | What |
| :--- | :--- |
| `src/agent_crew/` | The application: agents (`crew.py`, `desk.py`), chat and meetings (`chat.py`, `meeting.py`), background work (`jobs.py`, `runs.py`), proposals (`approvals.py`), checks (`checks.py`), storage (`store.py`, `library.py`), the web service (`web.py`, `routes/`) and the page (`static/`, plain JavaScript without a build step). |
| `tests/` | Pytest tests. They use a stand-in model and need no server. |
| `evaluation/` | The requests that measure the coordinator, the questions that measure the answers, and the documents for both. |
| `docs/threat-model.md` | The risks, what is done about each one and the test for it. |
| `Dockerfile`, `compose.yml` | The image and the single service with its data volume. |
| `pyproject.toml` | Python package metadata and dependencies. |

## Data and privacy

Your chats, documents and tasks stay on your computer, in the Docker volume `agent-crew_data`. They go only to the model server you set. The researcher sends its search words to OpenAlex; nothing else is sent there. In a meeting those words can hold details from your documents.

To delete data, open Archive and then **Delete data**. The traces in the work history are deleted too. Answers that quote a deleted document stay until you delete their chat, meeting or task. The settings of the agents stay.

The app has no login, so it answers only on this computer and refuses requests from other websites.

## Stopping

```bash
docker compose down
```

This keeps the `agent-crew_data` volume, so your data is preserved. Do not add `-v`, which deletes the volume.

## Development

Requires Python 3.12 or newer.

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

`.venv/bin/python -m agent_crew` starts the app without Docker. It then keeps its data in the `data/` folder.

## License

Copyright ozlemhakdagli. Licensed under the GNU Affero General Public License, version 3 or (at your option) any later version. See [LICENSE](LICENSE).
