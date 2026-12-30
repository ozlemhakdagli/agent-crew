import { $, api, button, currentLanguage, dueText, el, rich, t, today as day, when } from "./common.js";
import { working } from "./live.js";
import { approval, composer, crew, face, nameOf } from "./parts.js";
import { ask } from "./chat.js";

const card = (title, action, ...content) =>
  el(
    "section",
    { className: "card" },
    el("div", { className: "line" }, el("h3", { className: "grow", textContent: t(title) }), action),
    ...content,
  );
const link = (key, href) => el("a", { href, className: "small", textContent: t(key) });

export const heading = () => {
  const hour = new Date().getHours();
  return [
    t(hour < 11 ? "morning" : hour < 18 ? "day" : "evening"),
    new Date().toLocaleDateString(currentLanguage(), {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }),
  ];
};

export async function draw(page, again) {
  const now = await api("today");
  const late = now.tasks.filter((task) => task.due && task.due < day());
  const figure = (key, value, href, tone = "") =>
    el(
      "a",
      { href, className: "card figure quiet-link" },
      el("strong", { textContent: value, className: tone }),
      el("span", { className: "muted small", textContent: t(key) }),
    );
  const row = (task, why = "") =>
    el(
      "li",
      { className: "line" },
      el("input", {
        type: "checkbox",
        ariaLabel: `${t("markDone")}: ${task.title}`,
        onchange: async () => {
          await api(`tasks/${task.id}`, "PUT", { state: "done" });
          again();
        },
      }),
      el("span", { className: "grow" }, task.title, why && el("span", { className: "muted small" }, ` · ${why}`)),
      task.owner !== "me" && face(task.owner, true),
      task.due &&
        el("span", {
          className: `chip ${task.due < day() ? "chip-bad" : task.due === day() ? "chip-warn" : ""}`,
          textContent: dueText(task.due),
        }),
    );
  const focus = (now.focus ?? [])
    .map((item) => [now.tasks.find((task) => task.id === item.task), item.why])
    .filter(([task]) => task);
  const later = now.tasks.filter((task) => !focus.some(([chosen]) => chosen.id === task.id)); // no task is listed twice
  const points = (now.meeting?.summary ?? "")
    .split("\n")
    .filter((line) => line.trim())
    .slice(0, 3)
    .join("\n");
  const choosing = [...working.values()].some((step) => step.kind === "focus");

  page.replaceChildren(
    el(
      "div",
      { className: "stack today" },
      composer((text) => ask(text)).form,
      el(
        "div",
        { className: "figures" },
        figure("figWaiting", now.waiting.length, "#decisions"),
        figure("figOpen", now.tasks.length, "#tasks"),
        figure("figLate", late.length, "#tasks", late.length ? "chip-bad" : ""),
        figure("figSteps", now.steps, "#crew/day"),
      ),
      el(
        "div",
        { className: "two" },
        el(
          "div",
          { className: "stack" },
          card(
            "focusTitle",
            now.tasks.length > 0 &&
              button(
                t(choosing ? "focusWait" : focus.length ? "focusAgain" : "focusMake"),
                () => api("focus", "POST", { language: currentLanguage() }),
                { kind: "tiny" },
              ),
            focus.length
              ? el("ul", { className: "list" }, ...focus.map(([task, why]) => row(task, why)))
              : el("p", { className: "muted", textContent: t(now.tasks.length ? "focusNone" : "noTasks") }),
          ),
          later.length || !focus.length
            ? card(
                "soonTitle",
                link("all", "#tasks"),
                later.length
                  ? el("ul", { className: "list" }, ...later.slice(0, 3).map((task) => row(task)))
                  : el("p", { className: "muted", textContent: t("noTasks") }),
              )
            : null,
        ),
        el(
          "div",
          { className: "stack" },
          card(
            "waitingTitle",
            now.waiting.length > 1 && link("all", "#decisions"),
            ...(now.waiting.length
              ? now.waiting.slice(0, 1).map((item) => approval(item, again))
              : [el("p", { className: "muted", textContent: t("nothingWaiting") })]),
          ),
          card(
            "lastMeeting",
            link(now.meeting ? "open" : "startMeeting", now.meeting ? `#meetings/${now.meeting.id}` : "#meetings"),
            now.meeting
              ? el("p", {
                  className: "small muted",
                  textContent: `${now.meeting.title} · ${when(now.meeting.created)}`,
                })
              : null,
            now.meeting ? rich(points) : el("p", { className: "muted", textContent: t("noMeeting") }),
          ),
        ),
      ),
      el("section", { ariaLabel: t("crewNow") }, el("div", { className: "strip", id: "strip" })),
    ),
  );
  live();
}

/** Only the crew strip changes while agents work. */
export function live() {
  $("strip")?.replaceChildren(
    ...crew.agents.map((item) =>
      el(
        "a",
        { href: "#crew" },
        face(item.id),
        el("strong", { textContent: nameOf(item.id) }),
        el("span", {
          className: "small muted",
          textContent: working.get(item.id)?.title.slice(0, 40) ?? t(item.active ? "idle" : "off"),
        }),
      ),
    ),
  );
}
