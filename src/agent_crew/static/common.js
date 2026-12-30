// Shared by all pages: elements, texts in two languages, themes and API calls.

const remembered = {
  get(key) {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch {
      /* storage is blocked */
    }
  },
};

export const $ = (id) => document.getElementById(id);

/** Build an element. Text always goes in as text, never as HTML. */
export function el(tag, properties = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(properties)) {
    if (name in node) node[name] = value;
    else node.setAttribute(name, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** An icon from the sprite in index.html. */
export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

let texts = {};
let language = remembered.get("language") || (navigator.language?.startsWith("tr") ? "tr" : "en");
let onLanguage = () => {};

export const currentLanguage = () => language;

let nameAgent = () => "";
/** Texts can hold an agent's id, such as {compass}; its name depends on the theme. */
export const nameWith = (find) => {
  nameAgent = find;
};

export function t(key, values = {}) {
  return texts[language][key].replace(/\{(\w+)\}/g, (_, name) => values[name] ?? nameAgent(name));
}

/** The text of a message or an item that the server sends in both languages. */
export const both = (value) => value[language];

function applyLanguage() {
  renameThemes();
  document.documentElement.lang = language;
  document.title = t("title");
  for (const node of document.querySelectorAll("[data-text]")) node.textContent = t(node.dataset.text);
  for (const node of document.querySelectorAll("[data-placeholder]")) node.placeholder = t(node.dataset.placeholder);
  for (const node of document.querySelectorAll("[data-label]")) {
    node.setAttribute("aria-label", t(node.dataset.label));
    node.title = t(node.dataset.label);
  }
  drawStatus();
}

let renameThemes = () => {};
const themeName = (id) => t(`theme${id[0].toUpperCase()}${id.slice(1)}`);

/** The list opens above the button. Arrow keys try the themes on; a click or Enter also closes it. */
function themeList() {
  const list = $("themes"),
    page = document.documentElement;
  const names = () => {
    $("theme-now").dataset.theme = page.dataset.theme;
    $("theme-name").textContent = themeName(page.dataset.theme);
    $("theme-button").setAttribute("aria-label", `${t("theme")}: ${themeName(page.dataset.theme)}`);
    for (const label of list.children) label.lastChild.textContent = themeName(label.firstChild.value);
  };
  list.replaceChildren(
    ...THEMES.map((id) => {
      const radio = el("input", { type: "radio", name: "theme", value: id, checked: id === page.dataset.theme });
      const swatch = el("span", { className: "swatch" });
      swatch.dataset.theme = id;
      radio.addEventListener("change", () => {
        remembered.set("theme", id);
        page.dataset.theme = id;
        names();
        document.dispatchEvent(new Event("themechange"));
      });
      return el("label", {}, radio, swatch, el("span"));
    }),
  );
  list.addEventListener("pointerup", () => setTimeout(() => list.hidePopover()));
  list.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      list.hidePopover();
    }
  });
  list.addEventListener("toggle", (event) => {
    if (event.newState !== "open") return;
    const button = $("theme-button").getBoundingClientRect();
    Object.assign(list.style, {
      left: `${button.left}px`,
      width: `${button.width}px`,
      bottom: `${innerHeight - button.top + 6}px`,
      maxHeight: `${button.top - 14}px`,
    });
    list.querySelector(":checked").focus();
  });
  renameThemes = names;
}

export function start(pageTexts, whenLanguageChanges) {
  texts = pageTexts;
  onLanguage = whenLanguageChanges;
  for (const radio of document.getElementsByName("language")) {
    radio.checked = radio.value === language;
    radio.addEventListener("change", () => {
      language = radio.value;
      remembered.set("language", language);
      applyLanguage();
      onLanguage();
    });
  }
  themeList();
  $("menu-toggle").addEventListener("click", () => document.body.classList.toggle("menu-open"));
  applyLanguage();
  document.body.classList.remove("booting");
}

export async function api(path, method = "GET", body = undefined) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw { tr: "Uygulamaya ulaşılamadı. Çalışıyor mu?", en: "The app could not be reached. Is it running?" };
  }
  const data = response.headers.get("content-type")?.includes("json") ? await response.json() : null;
  if (response.ok) return data;
  throw data?.error ?? { tr: `Beklenmeyen hata (${response.status}).`, en: `Unexpected error (${response.status}).` };
}

const DAY = 86400000;
const localDay = (date) => new Date(date - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
export const today = () => localDay(new Date());

/** A due date the way people say it. */
export function dueText(due) {
  const days = Math.round((Date.parse(due) - Date.parse(today())) / DAY);
  if (days === 0) return t("dueToday");
  if (days === 1) return t("dueTomorrow");
  if (days < 0) return t("dueLate", { days: -days });
  return new Date(due + "T12:00").toLocaleDateString(language, {
    day: "numeric",
    month: "short",
    ...(days > 300 ? { year: "numeric" } : {}),
  });
}

export const when = (stamp) =>
  new Date(stamp).toLocaleString(language, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
export const clock = (stamp) => new Date(stamp).toLocaleTimeString(language, { hour: "2-digit", minute: "2-digit" });
export const seconds = (value) =>
  value < 90
    ? t("seconds", { n: value.toLocaleString(language, { maximumFractionDigits: value < 10 ? 1 : 0 }) })
    : t("minutes", { n: Math.round(value / 60) });

/** The small part of Markdown the agents use, built as elements so that no HTML can slip in. */
export function rich(text) {
  const box = el("div", { className: "rich" });
  let list = null;
  const line = (value) =>
    value.split(/\*\*(.+?)\*\*/).map((part, n) => (n % 2 ? el("strong", { textContent: part }) : part));
  for (const raw of text.split("\n")) {
    const row = raw.trim();
    const item = row.match(/^(?:[-*•]|(\d+)[.)])\s+(.*)/);
    if (item) {
      const tag = item[1] ? "ol" : "ul";
      if (list?.localName !== tag) box.append((list = el(tag, item[1] ? { start: Number(item[1]) } : {})));
      list.append(el("li", {}, ...line(item[2])));
      continue;
    }
    if (!row) continue;
    list = null;
    const head = row.match(/^#{1,6}\s+(.*)/);
    box.append(el(head ? "h4" : "p", {}, ...line(head ? head[1] : row)));
  }
  return box;
}

export function button(text, onclick, { name = "", kind = "", label = "" } = {}) {
  const node = el("button", { type: "button", className: kind }, name && icon(name), text);
  if (label) {
    node.title = label;
    node.setAttribute("aria-label", label);
  }
  node.addEventListener("click", async () => {
    node.disabled = true;
    try {
      notify();
      await onclick();
    } catch (error) {
      if (!error.tr) throw error;
      notify(error);
    } finally {
      node.disabled = false;
    }
  });
  return node;
}

let shownMessage = null;

/** Show an error or a notice in both languages; call with nothing to clear it. */
export function notify(message = null, kind = "error") {
  shownMessage = message && { message, kind };
  const box = $("notice");
  box.hidden = !message;
  box.className = `notice notice-${kind}`;
  box.textContent = message ? both(message) : "";
}

export const repeatNotice = () => shownMessage && notify(shownMessage.message, shownMessage.kind);

let ready = null;

function drawStatus() {
  $("dot").className = `dot ${ready === null ? "" : ready ? "ok" : "bad"}`;
  $("status").textContent = t(ready === null ? "checking" : ready ? "ready" : "notReady");
}

export const closeMenu = () => document.body.classList.remove("menu-open");

export async function showStatus() {
  try {
    ready = (await api("status")).ready;
  } catch {
    ready = false;
  }
  drawStatus();
}
