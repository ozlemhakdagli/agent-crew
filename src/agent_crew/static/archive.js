import { api, button, el, icon, rich, t, when } from "./common.js";
import { confirmed, empty } from "./parts.js";

export const heading = () => [t("pageArchive"), t("leadArchive")];

async function documents(again, id) {
  const [list, chosen] = await Promise.all([api("library"), id ? api(`library/${id}`) : null]);
  const file = el("input", { type: "file", accept: ".pdf,.txt,.md", hidden: true });
  file.addEventListener("change", async () => {
    const response = await fetch(`/api/library?name=${encodeURIComponent(file.files[0].name)}`, { method: "POST", body: file.files[0] });
    if (!response.ok) (await import("./common.js")).notify((await response.json()).error);
    await again();
  });
  return el("div", { className: "stack" },
    el("div", { className: "row" }, button(t("upload"), () => file.click(), { name: "upload", kind: "primary" }), file, el("span", { className: "small muted", textContent: t("uploadHint") })),
    list.length ? null : empty("noDocuments"),
    el("div", { className: "two" },
      list.length ? el("ul", { className: "list" }, ...list.map((item) => el("li", { className: `card ${item.id === id ? "marked" : ""}` },
        el("div", { className: "line" }, icon("doc"), el("a", { className: "grow", href: `#archive/${item.id}`, textContent: item.name })),
        el("div", { className: "row small" }, el("span", { className: "muted", textContent: `${when(item.added)} · ${t("pieces", { n: item.pieces })}` }),
          el("a", { className: "button tiny push", href: `/api/library/${item.id}/docx` }, icon("download"), t("word")),
          button("", async () => { if (confirmed()) { await api(`library/${item.id}`, "DELETE"); if (item.id === id) location.hash = "archive"; else await again(); } }, { name: "trash", kind: "quiet danger tiny", label: `${t("remove")}: ${item.name}` }))))) : null,
      chosen ? el("article", { className: "card" }, el("h3", { textContent: chosen.name }), rich(chosen.text.slice(0, 20000))) : null));
}

async function memory(again) {
  const list = await api("memory");
  const text = el("input", { type: "text", maxLength: 1000, required: true, placeholder: t("memoryPlaceholder"), ariaLabel: t("memoryPlaceholder") });
  const form = el("form", { className: "line" }, text, el("button", { className: "primary" }, icon("plus"), t("add")));
  form.addEventListener("submit", async (event) => { event.preventDefault(); if (text.value.trim()) { await api("memory", "POST", { text: text.value }); text.value = ""; await again(); } });
  return el("div", { className: "stack" }, el("p", { className: "small muted", textContent: t("memoryHint") }), form,
    list.length ? el("ul", { className: "card list" }, ...list.map((note) => el("li", { className: "line" }, icon("pin"), el("span", { className: "grow", textContent: note.text }), el("span", { className: "small muted", textContent: when(note.created) }),
      button("", async () => { await api(`memory/${note.id}`, "DELETE"); await again(); }, { name: "trash", kind: "quiet danger tiny", label: t("remove") })))) : empty("noMemory"));
}

export async function draw(page, again, part) {
  const inMemory = part === "memory";
  const tabs = el("div", { className: "tabs", role: "tablist" }, ...[[false, "documents", "archive"], [true, "memory", "archive/memory"]].map(([own, key, hash]) =>
    el("button", { type: "button", role: "tab", ariaSelected: String(own === inMemory), textContent: t(key), onclick: () => { location.hash = hash; } })));
  page.replaceChildren(tabs, inMemory ? await memory(again) : await documents(again, part));
}
