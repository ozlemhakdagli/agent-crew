// Pieces that more than one page shows: agent badges, proposals that wait for the user, warnings and steps.

import { $, api, both, button, dueText, el, icon, nameWith, notify, rich, seconds, t } from "./common.js";
import { working } from "./live.js";

export let crew = { agents: [], teams: {}, speakers: [], workers: [] };
export const loadCrew = async () => {
  crew = await api("crew");
  nameWith((id) => (agent(id) ? nameOf(id) : ""));
};
export const agent = (id) => crew.agents.find((item) => item.id === id);
const theme = () => document.documentElement.dataset.theme;
/** Themes with a scene give the crew nicknames; the plain themes use the job titles. */
export const titleOf = (item) => both(item.names[theme()] ?? item.name);
export const underTitle = (item) => both(item.names[theme()] ? item.name : item.task);
export const nameOf = (id) => (id === "me" ? t("me") : id === "user" ? t("you") : titleOf(agent(id)));
// The sea, space and forest themes keep the ship's instruments; every other theme has plain signs.
const PLAIN_ICONS = { compass: "people", spyglass: "lens", divider: "sum", lens: "eye", seal: "check" };
export const iconOf = (item) =>
  ["sea", "space", "forest"].includes(theme()) ? item.icon : (PLAIN_ICONS[item.id] ?? item.icon);

export function face(id, small = false) {
  if (id === "user" || id === "me")
    return el(
      "span",
      { className: `face user ${small ? "small-face" : ""}`, title: t("you") },
      t("youShort").slice(0, small ? 1 : 3),
    );
  return el(
    "span",
    { className: `face ${small ? "small-face" : ""} ${working.has(id) ? "on" : ""}`, title: nameOf(id) },
    icon(iconOf(agent(id))),
  );
}

export const empty = (key) => el("p", { className: "empty", textContent: t(key) });

export function warnings(list) {
  return list?.length
    ? el("ul", { className: "problems small" }, ...list.map((item) => el("li", { textContent: both(item) })))
    : null;
}

export function sources(list) {
  if (!list?.length) return null;
  return el(
    "details",
    { className: "small" },
    el("summary", { textContent: t("sources", { n: list.length }) }),
    el(
      "ol",
      { className: "sources" },
      ...list.map((item) => {
        const web = /^https?:/.test(item.url);
        return el(
          "li",
          { value: item.number },
          web ? el("a", { href: item.url, target: "_blank", rel: "noreferrer", textContent: item.title }) : item.title,
          item.year ? ` (${item.year})` : "",
        );
      }),
    ),
  );
}

export function steps(list) {
  return el(
    "ul",
    { className: "steps small" },
    ...list.map((step) =>
      el(
        "li",
        {},
        face(step.agent, true),
        el(
          "span",
          { className: "grow" },
          el("strong", { textContent: nameOf(step.agent) }),
          ` ${step.sent?.length ? t("sentTo", { names: step.sent.map(nameOf).join(", ") }) : step.note ? t("sentBack", { note: step.note }) : step.title}`,
        ),
        step.state === "running" ? null : el("span", { className: "muted", textContent: seconds(step.seconds) }),
      ),
    ),
  );
}

export function ownerSelect(value, label = t("ownerField")) {
  const select = el("select", { ariaLabel: label });
  for (const id of ["me", ...crew.workers])
    select.append(el("option", { value: id, textContent: nameOf(id), selected: id === value }));
  return select;
}

/** Bind a field name to an input, so that each control has a visible label. */
export const field = (key, input) => el("label", { className: "field small" }, t(key), input);

const KINDS = { task: "kindTask", document: "kindDocument", decision: "kindDecision" };
const ORIGINS = {
  chat: ["fromChat", (id) => `#chat/${id}`],
  meeting: ["fromMeeting", (id) => `#meetings/${id}`],
  task: ["fromTask", () => "#tasks"],
};

/** A link to where a proposal comes from, unless that was deleted or is the page we are on. */
function cameFrom(origin) {
  if (!origin) return null;
  const [key, address] = ORIGINS[origin.kind];
  const href = address(origin.id);
  if (href === location.hash) return null;
  return el("a", { href, className: "came-from small", textContent: t(key, { title: origin.title }) });
}

/** A proposal with what the user needs for a yes or no. `done` runs after the answer. */
export function approval(item, done) {
  const question = item.kind === "decision";
  const box = el("div", { className: "card" });
  let changes = {};
  const draw = (editing) => {
    const title = el("input", { type: "text", value: item.title, maxLength: 300 });
    const due = el("input", { type: "date", value: item.due ?? "" });
    const owner = item.kind === "task" ? ownerSelect(item.owner) : null;
    const text = el("textarea", { rows: 12, value: item.text ?? "" });
    const answer = (accept) => async () => {
      if (editing)
        changes = {
          title: title.value,
          ...(item.kind === "task" ? { due: due.value, owner: owner.value } : {}),
          ...(item.kind === "document" ? { text: text.value } : {}),
        };
      await api(`approvals/${item.id}`, "POST", { accept, ...(accept ? changes : {}) });
      await done?.();
    };
    box.replaceChildren(
      ...[
        el(
          "div",
          { className: "line" },
          face(item.agent, true),
          el(
            "div",
            { className: "grow" },
            el("p", {
              className: "small muted",
              textContent: `${t(KINDS[item.kind])} · ${t("suggestedBy", { name: nameOf(item.agent) })}`,
            }),
            editing ? null : el("strong", { textContent: item.title }),
            cameFrom(item.origin),
          ),
        ),
        editing && field("titleField", title),
        editing &&
          item.kind === "task" &&
          el("div", { className: "row" }, field("dueField", due), field("ownerField", owner)),
        editing && item.kind === "document" && field("textField", text),
        !editing &&
          item.kind === "task" &&
          el(
            "div",
            { className: "row small" },
            item.due && el("span", { className: "chip", textContent: dueText(item.due) }),
            el("span", { className: "chip" }, nameOf(item.owner)),
          ),
        !editing &&
          item.kind === "document" &&
          el("details", { className: "small" }, el("summary", { textContent: t("textField") }), rich(item.text)),
        item.state === "waiting" && warnings(item.warnings),
        sources(item.sources),
        item.state === "waiting"
          ? el(
              "div",
              { className: "row" },
              button(t(question ? "yes" : "accept"), answer(true), { kind: "primary tiny" }),
              button(t(question ? "no" : "reject"), answer(false), { kind: "tiny" }),
              !question && button(t(editing ? "cancel" : "edit"), () => draw(!editing), { kind: "quiet tiny" }),
            )
          : el("span", {
              className: `chip ${item.state === "approved" ? "chip-ok" : "chip-bad"}`,
              textContent: t(item.state),
            }),
      ].filter(Boolean),
    );
  };
  draw(false);
  return box;
}

/** The box for a new message: Enter sends, Shift+Enter starts a new line. `send` gets the trimmed text. */
export function composer(send, { value = "", disabled = false } = {}) {
  const input = el("textarea", {
    rows: 1,
    maxLength: 4000,
    required: true,
    placeholder: t("askCrew"),
    ariaLabel: t("askCrew"),
    value,
  });
  const form = el(
    "form",
    { className: "ask" },
    input,
    el("button", { className: "primary icon-button", title: t("send"), ariaLabel: t("send"), disabled }, icon("send")),
  );
  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    form.requestSubmit();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (input.value.trim() && !disabled) send(input.value.trim());
  });
  return { form, input };
}

/** Tabs that lead to an address each: [address, text key]. */
export const tabs = (list, current) =>
  el(
    "div",
    { className: "tabs", role: "tablist" },
    ...list.map(([hash, key]) =>
      el("button", {
        type: "button",
        role: "tab",
        ariaSelected: String(hash === current),
        textContent: t(key),
        onclick: () => {
          location.hash = hash;
        },
      }),
    ),
  );

/** A bin that asks first. `done` runs after the item is gone. */
export const bin = (path, done, { name = "", kind = "" } = {}) =>
  button(
    "",
    async () => {
      if (!confirm(t("sure"))) return;
      await api(path, "DELETE");
      await done();
    },
    { name: "trash", kind: `quiet danger ${kind}`, label: name ? `${t("remove")}: ${name}` : t("remove") },
  );

export const waitingCount = (count) => {
  const badge = $("count-decisions");
  if (badge) {
    badge.hidden = !count;
    badge.textContent = count;
  }
};
export const say = (key) => notify({ tr: t(key), en: t(key) }, "ok");
