import { $, api, both, button, currentLanguage, el, icon, notify, rich, seconds, t, when } from "./common.js";
import { approval, bin, composer, face, nameOf, say, sources, steps, warnings } from "./parts.js";

let running = null; // { chat, run, steps } of the message that is being worked on
let drafts = "";

/** Send a message from anywhere and open its chat. */
export async function ask(text, chat = null) {
  const sent = await api("chats/messages", "POST", { text, chat, language: currentLanguage() }).catch(notify);
  if (!sent) return false;
  running = { ...sent, steps: [] };
  if (location.hash === `#chat/${sent.chat}`) dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = `chat/${sent.chat}`;
  return true;
}

export const heading = () => [t("pageChat"), t("leadChat")];

function reply(message, again, approvals, runs) {
  if (message.error)
    return el(
      "article",
      { className: "reply" },
      face("compass"),
      el("p", { className: "notice notice-error", textContent: both(message.error) }),
    );
  const run = runs.find((item) => item.id === message.run);
  const waiting = message.approvals.map((id) => approvals.find((item) => item.id === id)).filter(Boolean);
  const shownAbove = { warnings: [], sources: [] }; // the answer itself lists them
  return el(
    "article",
    { className: "reply" },
    face(message.agents.at(-1)),
    el(
      "div",
      { className: "body" },
      el(
        "p",
        { className: "small" },
        el("strong", { textContent: message.agents.map(nameOf).join(" + ") }),
        el("span", { className: "muted", textContent: ` · ${when(message.at)}` }),
      ),
      rich(message.text),
      warnings(message.warnings),
      message.work.length && !message.warnings.length
        ? el("p", {}, el("span", { className: "chip chip-ok" }, icon("seal"), t("checked")))
        : null,
      sources(message.sources),
      ...waiting.map((item) => approval({ ...item, ...shownAbove }, again)),
      run &&
        el(
          "details",
          { className: "small" },
          el("summary", {
            textContent: t("how", {
              n: run.steps.length,
              time: seconds(run.steps.reduce((sum, step) => sum + step.seconds, 0)),
            }),
          }),
          steps(run.steps),
        ),
      el(
        "div",
        {},
        button(
          t("remember"),
          async () => {
            await api("memory", "POST", { text: message.text.slice(0, 1000) });
            say("remembered");
          },
          { name: "pin", kind: "quiet tiny" },
        ),
      ),
    ),
  );
}

export async function draw(page, again, id) {
  const [list, chat, approvals, runs] = await Promise.all([
    api("chats"),
    id ? api(`chats/${id}`) : null,
    api("approvals"),
    api("runs"),
  ]);
  if (running && running.chat === id && !chat.busy) running = null;
  if (chat?.busy && running?.chat !== id) {
    const run = runs.find((item) => item.subject === id && ["queued", "running"].includes(item.state));
    if (run) running = { chat: id, run: run.id, steps: run.steps };
  }
  const thread = el("div", { className: "thread" });
  if (!chat) {
    thread.append(
      el(
        "div",
        { className: "hello" },
        face("compass"),
        el("h2", { textContent: t("hello") }),
        el(
          "div",
          { className: "row" },
          ...["example1", "example2", "example3", "example4"].map((key) => button(t(key), () => ask(t(key)))),
        ),
      ),
    );
  }
  for (const message of chat?.messages ?? []) {
    thread.append(
      message.role === "user"
        ? el("p", { className: "said-by-user", textContent: message.text })
        : reply(message, again, approvals, runs),
    );
  }
  if (chat?.busy) thread.append(el("article", { className: "reply", id: "working" }));

  const send = async (text) => {
    drafts = "";
    if (!(await ask(text, id))) drafts = text;
  };
  const { form, input } = composer(send, { value: drafts, disabled: Boolean(chat?.busy) });
  input.addEventListener("input", () => {
    drafts = input.value;
  });

  page.replaceChildren(
    el(
      "div",
      { className: "split" },
      el(
        "nav",
        { className: "side-list", ariaLabel: t("pageChat") },
        el("a", { href: "#chat", className: "button" }, icon("plus"), t("newChat")),
        ...list.map((item) =>
          el(
            "a",
            { href: `#chat/${item.id}`, ...(item.id === id ? { ariaCurrent: "page" } : {}) },
            el("span", { textContent: item.title }),
            el("span", { className: "small muted", textContent: when(item.updated) }),
          ),
        ),
      ),
      el("div", { className: "talk" }, thread, form),
    ),
  );
  live();
  thread.scrollTop = thread.scrollHeight;
  if (matchMedia("(min-width: 900px)").matches) input.focus();
}

export const actions = (again, id) =>
  id
    ? [
        bin(`chats/${id}`, () => {
          location.hash = "chat";
        }),
      ]
    : [];

export function live(events = []) {
  if (!running) return;
  for (const event of events)
    if (event.type === "step" && event.run === running.run) {
      const known = running.steps.findIndex((step) => step.at === event.at && step.agent === event.agent);
      if (known < 0) running.steps.push(event);
      else running.steps[known] = event;
    }
  const last = running.steps.at(-1);
  $("working")?.replaceChildren(
    face(last?.agent ?? "compass"),
    el(
      "div",
      { className: "body card" },
      running.steps.length ? steps(running.steps) : el("p", { className: "muted", textContent: t("queued") }),
      el(
        "div",
        {},
        button(t("stop"), () => api(`runs/${running.run}/stop`, "POST"), { name: "stop", kind: "tiny" }),
      ),
    ),
  );
}
