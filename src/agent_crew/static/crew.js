import { $, api, both, button, clock, el, icon, seconds, t, today, when } from "./common.js";
import { working } from "./live.js";
import { agent, crew, empty, face, iconOf, loadCrew, say, tabs, titleOf, underTitle } from "./parts.js";
import { animate } from "./scene.js";

const PLACES = {
  compass: [50, 11],
  spyglass: [16, 53],
  logbook: [16, 79],
  quill: [50, 46],
  almanac: [50, 65.5],
  divider: [50, 85],
  lens: [84, 53],
  seal: [84, 79],
};
const TEAM_PLACES = { discovery: [16, 38], production: [50, 34], control: [84, 38] };
let played = null; // during a replay: agent -> title

export const heading = () => [t("pageCrew"), t("leadCrew")];

function place(node, [x, y]) {
  node.style.left = `${x}%`;
  node.style.top = `${y}%`;
  return node;
}

function wire(path, id) {
  const line = document.createElementNS("http://www.w3.org/2000/svg", "path");
  line.setAttribute("d", path);
  line.dataset.wire = id;
  return line;
}

function map() {
  const wires = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  wires.setAttribute("class", "wires");
  wires.setAttribute("viewBox", "0 0 100 100");
  wires.setAttribute("preserveAspectRatio", "none");
  wires.setAttribute("aria-hidden", "true");
  const canvas = el("canvas", { ariaHidden: "true" });
  const scene = el("div", { className: "scene" }, canvas, wires);
  const [cx, cy] = PLACES.compass;
  for (const [team, [x, y]] of Object.entries(TEAM_PLACES)) {
    for (const member of crew.agents.filter((item) => item.team === team)) {
      const [, my] = PLACES[member.id];
      const way = x > 50 ? 1 : -1; // the outer columns branch outwards, so nothing crosses
      wires.append(
        wire(
          `M${cx} ${cy + 13} C${cx} ${y - 5} ${x} ${y - 12} ${x} ${y - 3} M${x + way * 3} ${y} L${x + way * 8} ${y} L${x + way * 8} ${my} L${x + way * 2.4} ${my}`,
          member.id,
        ),
      );
    }
    scene.append(place(el("span", { className: "team", textContent: both(crew.teams[team]) }), [x, y]));
  }
  for (const item of crew.agents) {
    scene.append(
      place(
        el(
          "button",
          {
            type: "button",
            className: `node ${item.id === "compass" ? "captain" : ""} ${item.active ? "" : "off"}`,
            id: `node-${item.id}`,
            onclick: () => {
              location.hash = `crew/${item.id}`;
            },
          },
          el("span", { className: "face" }, icon(iconOf(item))),
          el("strong", { textContent: titleOf(item) }),
          el("span", { className: "role", textContent: underTitle(item) }),
          el("span", { className: "doing" }),
        ),
        PLACES[item.id],
      ),
    );
  }
  animate(canvas);
  return scene;
}

function week(item) {
  const top = Math.max(...item.week, 1);
  return el(
    "div",
    {
      className: "bars",
      role: "img",
      ariaLabel: `${t("week")}: ${item.week.join(", ")}`,
      title: `${t("week")}: ${item.week.join(", ")}`,
    },
    ...item.week.map((count) => {
      const bar = el("i", { className: count ? "" : "none" });
      bar.style.height = `${Math.max((count / top) * 100, 4)}%`;
      return bar;
    }),
  );
}

const lastWork = (item) =>
  el("p", {
    className: "small muted",
    textContent: item.last ? t("lastDid", { when: when(item.last.at), what: item.last.title }) : t("neverDid"),
  });

const cards = () =>
  el(
    "div",
    { className: "agents" },
    ...crew.agents.map((item) =>
      el(
        "article",
        { className: "card" },
        el(
          "div",
          { className: "line" },
          face(item.id),
          el(
            "div",
            { className: "grow" },
            el("strong", { textContent: titleOf(item) }),
            el("p", { className: "small muted", textContent: underTitle(item) }),
          ),
          el("span", {
            className: `chip ${working.has(item.id) ? "chip-warn" : ""}`,
            textContent: working.has(item.id) ? t("columnRunning") : t(item.active ? "idle" : "off"),
          }),
        ),
        el("p", { className: "small", textContent: both(item.does) }),
        week(item),
        el("p", {
          className: "small muted",
          textContent: `${t("stepsToday", { n: item.today })} · ${seconds(item.today_seconds)}`,
        }),
        lastWork(item),
        el("a", { href: `#crew/${item.id}`, className: "small", textContent: t("edit") }),
      ),
    ),
  );

async function dayFlow() {
  const list = (await api(`runs?day=${today()}`)).flatMap((run) => run.steps);
  if (!list.length) return empty("noDay");
  const start = Math.min(...list.map((step) => Date.parse(step.at)));
  const end = Math.max(...list.map((step) => Date.parse(step.at) + step.seconds * 1000), start + 60000);
  const lanes = crew.agents.flatMap((item) => {
    const lane = el("div", { className: "lane" });
    for (const step of list.filter((one) => one.agent === item.id)) {
      const bar = el("i", {
        className: step.state,
        title: `${clock(step.at)} · ${seconds(step.seconds)} · ${step.title}`,
      });
      bar.style.left = `${((Date.parse(step.at) - start) / (end - start)) * 100}%`;
      bar.style.width = `${((step.seconds * 1000) / (end - start)) * 100}%`;
      lane.append(bar);
    }
    return [el("span", { className: "line small" }, face(item.id, true), titleOf(item)), lane];
  });
  return el(
    "div",
    { className: "card" },
    el(
      "div",
      { className: "day" },
      ...lanes,
      el("span"),
      el(
        "div",
        { className: "hours small muted" },
        ...[0, 0.5, 1].map((part) => el("span", { textContent: clock(start + (end - start) * part) })),
      ),
    ),
  );
}

function details(item, again) {
  const onDuty = el("input", { type: "checkbox", checked: item.active, disabled: item.fixed });
  const note = el("textarea", { rows: 3, maxLength: 500, value: item.note, placeholder: t("notePlaceholder") });
  return el(
    "section",
    { className: "card marked" },
    el(
      "div",
      { className: "line" },
      face(item.id),
      el(
        "div",
        { className: "grow" },
        el("h3", { textContent: titleOf(item) }),
        el("p", {
          className: "small muted",
          textContent: `${underTitle(item)}${item.by_code ? ` · ${t("byCode")}` : ""}`,
        }),
      ),
      el("a", { href: "#crew", className: "button tiny", textContent: t("cancel") }),
    ),
    el("p", { textContent: both(item.does) }),
    lastWork(item),
    el("label", { className: "check" }, onDuty, t("onDuty")),
    item.by_code ? null : el("label", { className: "field small" }, t("noteField"), note),
    el(
      "div",
      {},
      button(
        t("save"),
        async () => {
          await api(`crew/${item.id}`, "PUT", { active: onDuty.checked, note: note.value });
          await loadCrew();
          await again();
          say("saved");
        },
        { kind: "primary tiny" },
      ),
    ),
  );
}

export async function draw(page, again, part) {
  await loadCrew();
  const content = { cards, day: dayFlow }[part] ?? map;
  const chosen = agent(part);
  const bar = tabs(
    [
      ["crew", "tabMap"],
      ["crew/cards", "tabCards"],
      ["crew/day", "tabDay"],
    ],
    content === map ? "crew" : `crew/${part}`,
  );
  const chips = el("div", { className: "row small", id: "crew-chips" });
  page.replaceChildren(
    bar,
    el("div", { className: "stack" }, chosen && details(chosen, again), chips, await content()),
  );
  live();
}

export function live() {
  const busy = played ?? new Map([...working].map(([id, step]) => [id, step.title]));
  const steps = crew.agents.reduce((sum, item) => sum + item.today, 0);
  const spent = crew.agents.reduce((sum, item) => sum + item.today_seconds, 0);
  $("crew-chips")?.replaceChildren(
    ...[
      t("working", { n: busy.size }),
      t("idleCount", { n: crew.agents.filter((item) => item.active).length - busy.size }),
      t("stepsToday", { n: steps }),
      t("timeToday", { time: seconds(spent) }),
    ].map((text, n) => el("span", { className: `chip ${n === 0 && busy.size ? "chip-warn" : ""}`, textContent: text })),
  );
  for (const item of crew.agents) {
    const node = $(`node-${item.id}`);
    if (!node) continue;
    const doing = busy.get(item.id);
    node.classList.toggle("on", doing !== undefined);
    node.querySelector(".face").classList.toggle("on", doing !== undefined);
    node.querySelector(".doing").textContent = (doing ?? "").slice(0, 70);
    document.querySelector(`[data-wire="${item.id}"]`)?.classList.toggle("on", doing !== undefined);
  }
}

const pause = (time) => new Promise((done) => setTimeout(done, time));

/** Show the last job again on the map, squeezed into at most twelve seconds. */
async function replay() {
  const run = (await api("runs")).find(
    (item) => item.state === "done" && item.steps.length > 1 && item.kind !== "focus",
  );
  if (!run) return say("noRun");
  if (location.hash !== "#crew") {
    location.hash = "crew";
    await pause(400);
  }
  const total = run.steps.reduce((sum, step) => sum + step.seconds, 0);
  for (const step of run.steps) {
    played = new Map([[step.agent, step.title]]);
    live();
    await pause(Math.max(700, (step.seconds / Math.max(total, 1)) * 9000));
    if (!location.hash.startsWith("#crew") || working.size) break;
  }
  played = null;
  live();
}

export const actions = () => [button(t("replay"), replay, { name: "play" })];
