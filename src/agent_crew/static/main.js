// The menu, the pages and what happens when the crew reports something new.

import { $, api, closeMenu, el, icon, notify, repeatNotice, showStatus, start, t } from "./common.js";
import { connect, listen, working } from "./live.js";
import { loadCrew, nameOf, waitingCount } from "./parts.js";
import { animate } from "./scene.js";
import { texts } from "./texts.js";
import * as archive from "./archive.js";
import * as chat from "./chat.js";
import * as crew from "./crew.js";
import * as decisions from "./decisions.js";
import * as meetings from "./meetings.js";
import * as tasks from "./tasks.js";
import * as today from "./today.js";

const PAGES = [
  ["today", "sun", today],
  ["chat", "chat", chat],
  ["crew", "people", crew],
  ["meetings", "table", meetings],
  ["tasks", "tasks", tasks],
  ["decisions", "check", decisions],
  ["archive", "books", archive],
];
const key = (id) => `page${id[0].toUpperCase()}${id.slice(1)}`;
const here = () => {
  const [id, part] = location.hash.slice(1).split("/");
  return [PAGES.find(([page]) => page === id) ?? PAGES[0], part];
};

let turn = 0;
let late = null;

async function show() {
  const mine = ++turn;
  const [[id, , page], part] = here();
  for (const link of document.querySelectorAll("#menu a")) {
    if (link.hash === `#${id}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  // Drawn aside first, so that a slow answer never overwrites a newer page.
  const sheet = el("div", { id: "page", className: "page" });
  const top = $("page").dataset.at === location.hash ? $("page").scrollTop : 0;
  try {
    const old = $("page");
    sheet.dataset.at = location.hash;
    if (old.dataset.at === location.hash) {
      await page.draw(old, show, part);
      if (mine === turn) old.scrollTop = top;
    } else {
      await page.draw(sheet, show, part);
      if (mine !== turn) return;
      old.replaceWith(sheet);
      page.live?.();
    }
  } catch (error) {
    if (!error.tr) throw error;
    if (mine === turn) notify(error);
    if (part) {
      history.replaceState(null, "", `#${id}`); // no hashchange, which would clear the notice
      await show();
    }
    return;
  }
  const [title, lead] = page.heading();
  $("heading").textContent = title;
  $("lead").textContent = lead;
  $("actions").replaceChildren(...(page.actions?.(show, part) ?? []));
}

/** Do not redraw under the user's fingers: wait until the field is left or empty. */
function showSoon() {
  clearTimeout(late);
  late = setTimeout(() => {
    const field = document.activeElement;
    const typing =
      $("page").contains(field) &&
      field.matches("input[type=text], input[type=date], textarea, select") &&
      (field.value || field.matches("select")) &&
      !(here()[0][0] === "chat" && field.closest("form.ask")); // the chat keeps its own draft
    if (typing) showSoon();
    else show();
  }, 150);
}

async function count() {
  waitingCount((await api("approvals")).filter((item) => item.state === "waiting").length);
}

function showBusy() {
  const [id, step] = [...working].at(-1) ?? [];
  $("busy").hidden = !id;
  if (id)
    $("busy").replaceChildren(
      icon("play"),
      el("span", { textContent: `${nameOf(id)}: ${step.title}`, title: step.title }),
    );
}

function drawMenu() {
  $("menu").replaceChildren(
    ...PAGES.map(([id, image]) =>
      el(
        "li",
        {},
        el(
          "a",
          { href: `#${id}` },
          icon(image),
          el("span", { textContent: t(key(id)) }),
          id === "decisions" && el("span", { className: "count", id: "count-decisions", hidden: true }),
        ),
      ),
    ),
  );
}

start(texts, async () => {
  drawMenu();
  repeatNotice();
  showBusy();
  await count();
  await show();
});
drawMenu();
animate($("small-scene"), true);
showStatus();
setInterval(showStatus, 30000);
await loadCrew().catch(notify);
document.addEventListener("themechange", async () => {
  // the crew's names change with the theme
  const chosen = document.activeElement;
  showBusy();
  await show();
  if (chosen?.name === "theme") chosen.focus(); // the chat page takes the focus for its text box
});
addEventListener("unhandledrejection", (event) => {
  if (!event.reason?.tr) return;
  event.preventDefault();
  notify(event.reason);
});
addEventListener("hashchange", () => {
  notify();
  closeMenu();
  show();
});
await show();
count().catch(notify);

listen(async (events) => {
  const [[, , page], part] = here();
  showBusy();
  page.live?.(events);
  const news =
    events.length === 0 ||
    events.some(
      (event) =>
        event.type === "changed" || (event.type === "run" && event.state !== "queued") || page.follows?.(event, part),
    );
  if (!news) return;
  if (events.some((event) => event.type === "run" || event.what === "crew")) await loadCrew().catch(() => {});
  count().catch(() => {});
  showSoon();
});
connect();
