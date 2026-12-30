import { api, both, button, currentLanguage, dueText, el, icon, rich, t, today } from "./common.js";
import { bin, face, nameOf, ownerSelect, sources, warnings } from "./parts.js";

export const heading = () => [t("pageTasks"), t("leadTasks")];

function card(task, again) {
  const change = (body) => async () => {
    await api(`tasks/${task.id}`, "PUT", body);
    await again();
  };
  const owner = ownerSelect(task.owner);
  owner.addEventListener("change", () => change({ owner: owner.value })());
  const result = task.result;
  return el(
    "li",
    { className: "card" },
    el(
      "div",
      { className: "line" },
      face(task.owner, true),
      el("strong", { className: "grow", textContent: task.title }),
    ),
    el(
      "div",
      { className: "row small" },
      task.due &&
        el("span", {
          className: `chip ${task.state !== "done" && task.due < today() ? "chip-bad" : ""}`,
          textContent: task.state === "done" ? task.due : dueText(task.due),
        }),
      task.state === "open" ? owner : el("span", { className: "chip", textContent: nameOf(task.owner) }),
    ),
    result?.error && el("p", { className: "small chip-bad", textContent: both(result.error) }),
    result?.text
      ? el(
          "details",
          { className: "small" },
          el("summary", { textContent: t("result") }),
          rich(result.text),
          warnings(result.warnings),
          sources(result.sources),
        )
      : null,
    task.state === "running"
      ? el(
          "div",
          {},
          button(t("stop"), () => api(`runs/${task.run}/stop`, "POST"), { name: "stop", kind: "tiny" }),
        )
      : el(
          "div",
          { className: "row" },
          task.state === "open" &&
            task.owner !== "me" &&
            button(
              t("runTask"),
              () => api(`tasks/${task.id}/run`, "POST", { language: currentLanguage() }).then(again),
              { name: "play", kind: "primary tiny" },
            ),
          task.state === "open"
            ? button(t("markDone"), change({ state: "done" }), { name: "check", kind: "tiny" })
            : button(t("reopen"), change({ state: "open" }), { kind: "tiny" }),
          bin(`tasks/${task.id}`, again, { name: task.title, kind: "tiny push" }),
        ),
  );
}

export async function draw(page, again) {
  const list = await api("tasks");
  const title = el("input", {
    type: "text",
    maxLength: 200,
    required: true,
    placeholder: t("taskPlaceholder"),
    ariaLabel: t("taskPlaceholder"),
  });
  const due = el("input", { type: "date", ariaLabel: t("dueField"), title: t("dueField") });
  const owner = ownerSelect("me");
  const form = el(
    "form",
    { className: "add" },
    title,
    due,
    owner,
    el("button", { className: "primary" }, icon("plus"), t("add")),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!title.value.trim()) return;
    await api("tasks", "POST", { title: title.value, due: due.value, owner: owner.value });
    title.value = "";
    await again();
  });
  page.replaceChildren(
    el(
      "div",
      { className: "stack" },
      form,
      el(
        "div",
        { className: "board" },
        ...[
          ["open", "columnOpen"],
          ["running", "columnRunning"],
          ["done", "columnDone"],
        ].map(([state, key]) => {
          const own = list.filter((task) => task.state === state);
          return el(
            "section",
            { className: "column" },
            el("h3", {}, t(key), el("span", { className: "chip", textContent: own.length })),
            own.length
              ? el("ul", { className: "list" }, ...own.map((task) => card(task, again)))
              : el("p", { className: "small muted", textContent: t("nothingHere") }),
          );
        }),
      ),
    ),
  );
}
