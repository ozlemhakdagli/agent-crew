import { api, both, button, currentLanguage, el, icon, rich, t, when } from "./common.js";
import { working } from "./live.js";
import { approval, bin, crew, face, nameOf, sources, warnings } from "./parts.js";

const STAGES = [
  ["agenda", "stageAgenda"],
  ["discussion", "stageDiscussion"],
  ["assignment", "stageAssignment"],
  ["work", "stageWork"],
  ["closing", "stageClosing"],
];
const STATES = { running: "stateRunning", done: "stateDone", failed: "stateFailed", stopped: "stateStopped" };
const TONES = { running: "chip-warn", done: "chip-ok", failed: "chip-bad", stopped: "" };
let draft = "";

export const heading = () => [t("pageMeetings"), t("leadMeetings")];

function opening() {
  const topic = el("input", { type: "text", maxLength: 300, placeholder: t("topicPlaceholder") });
  const boxes = crew.speakers
    .filter((id) => crew.agents.find((item) => item.id === id).active)
    .map((id) => [id, el("input", { type: "checkbox", checked: true })]);
  return el(
    "section",
    { className: "card" },
    el("h3", { textContent: t("newMeeting") }),
    el("label", { className: "field small" }, t("topic"), topic),
    el("p", { className: "small muted", textContent: t("who") }),
    el("div", { className: "members" }, ...boxes.map(([id, box]) => el("label", {}, face(id, true), nameOf(id), box))),
    el(
      "div",
      {},
      button(
        t("begin"),
        async () => {
          const members = boxes.filter(([, box]) => box.checked).map(([id]) => id);
          location.hash = `meetings/${(await api("meetings", "POST", { topic: topic.value, members, language: currentLanguage() })).meeting}`;
        },
        { name: "play", kind: "primary" },
      ),
    ),
  );
}

function detail(meeting, approvals, again) {
  const live = meeting.state === "running";
  const at = meeting.state === "done" ? STAGES.length : STAGES.findIndex(([id]) => id === meeting.stage);
  const note = el("input", {
    type: "text",
    maxLength: 1000,
    placeholder: t("sayPlaceholder"),
    ariaLabel: t("sayPlaceholder"),
    value: draft,
  });
  note.addEventListener("input", () => {
    draft = note.value;
  });
  const sayForm = el(
    "form",
    { className: "row" },
    el("div", { className: "grow" }, note),
    el("button", { textContent: t("say") }),
  );
  sayForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!note.value.trim()) return;
    note.blur();
    await api(`meetings/${meeting.id}/notes`, "POST", { text: note.value });
    draft = "";
    again();
  });
  const speaker = live && [...working.values()].find((step) => step.subject === meeting.id);
  return el(
    "div",
    { className: "stack" },
    el(
      "section",
      { className: "card" },
      el(
        "div",
        { className: "line" },
        el(
          "div",
          { className: "grow" },
          el("h3", { textContent: meeting.title }),
          el("p", { className: "small muted", textContent: when(meeting.created) }),
        ),
        el("span", { className: `chip ${TONES[meeting.state]}`, textContent: t(STATES[meeting.state]) }),
        live
          ? button(t("stop"), () => api(`runs/${meeting.run}/stop`, "POST"), { name: "stop", kind: "tiny" })
          : el(
              "a",
              { className: "button tiny", href: `/api/meetings/${meeting.id}/docx` },
              icon("download"),
              t("minutesWord"),
            ),
        !live &&
          bin(
            `meetings/${meeting.id}`,
            () => {
              location.hash = "meetings";
            },
            { kind: "tiny" },
          ),
      ),
      el(
        "ol",
        { className: "stages" },
        ...STAGES.map(([, key], n) =>
          el("li", { className: n < at ? "past" : n === at ? "now" : "", textContent: t(key) }),
        ),
      ),
      meeting.agenda.length
        ? el(
            "div",
            { className: "row" },
            ...meeting.agenda.map((item, n) => el("span", { className: "chip", textContent: `${n + 1}. ${item}` })),
          )
        : null,
      meeting.error && el("p", { className: "notice notice-error", textContent: both(meeting.error) }),
    ),
    meeting.summary
      ? el(
          "section",
          { className: "card marked" },
          el("h3", { textContent: t("summary") }),
          rich(meeting.summary),
          warnings(meeting.warnings),
        )
      : null,
    ...meeting.approvals
      .map((id) => approvals.find((item) => item.id === id))
      .filter(Boolean)
      .map((item) => approval(item, again)),
    el(
      "section",
      { className: "card" },
      el("h3", { textContent: t("talk") }),
      ...meeting.lines.map((line) =>
        el(
          "div",
          { className: "speech" },
          face(line.agent),
          el("div", {}, el("strong", { className: "small", textContent: nameOf(line.agent) }), rich(line.text)),
        ),
      ),
      speaker
        ? el(
            "div",
            { className: "speech" },
            face(speaker.agent),
            el("p", { className: "muted" }, `${nameOf(speaker.agent)}: ${speaker.title}…`),
          )
        : null,
      live ? sayForm : null,
    ),
    at >= 3 || meeting.jobs.length
      ? el(
          "section",
          { className: "card" },
          el("h3", { textContent: t("jobs") }),
          meeting.jobs.length ? null : el("p", { className: "muted", textContent: t("noJobs") }),
          ...meeting.jobs.map((job) =>
            el(
              "div",
              { className: "speech" },
              face(job.agent),
              el(
                "div",
                { className: "stack" },
                el(
                  "div",
                  {},
                  el("strong", { textContent: `${nameOf(job.agent)}: ${job.task}` }),
                  job.why && el("p", { className: "small muted", textContent: t("why", { why: job.why }) }),
                ),
                job.result
                  ? el("details", { open: live }, el("summary", { textContent: t("result") }), rich(job.result))
                  : null,
                warnings(job.warnings),
              ),
            ),
          ),
          sources(meeting.sources),
        )
      : null,
  );
}

export async function draw(page, again, id) {
  const [list, meeting, approvals] = await Promise.all([
    api("meetings"),
    id ? api(`meetings/${id}`) : null,
    id ? api("approvals") : [],
  ]);
  const top = page.querySelector(".meeting-body")?.scrollTop ?? 0;
  const body = el("div", { className: "meeting-body" }, meeting ? detail(meeting, approvals, again) : opening());
  page.replaceChildren(
    el(
      "div",
      { className: "split" },
      el(
        "nav",
        { className: "side-list", ariaLabel: t("pageMeetings") },
        el("a", { href: "#meetings", className: "button" }, icon("plus"), t("newMeeting")),
        ...list.map((item) =>
          el(
            "a",
            { href: `#meetings/${item.id}`, ...(item.id === id ? { ariaCurrent: "page" } : {}) },
            el("span", { textContent: item.title }),
            el("span", {
              className: "small muted",
              textContent: `${when(item.created)} · ${item.waiting ? t("waitingCount", { n: item.waiting }) : t(STATES[item.state])}`,
            }),
          ),
        ),
      ),
      body,
    ),
  );
  body.scrollTop = top;
}

/** The last line of the talk shows who is speaking, so the page follows every step. */
export const follows = (event, id) => event.type === "step" && event.subject === id;
