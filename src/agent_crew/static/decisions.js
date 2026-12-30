import { api, el, t } from "./common.js";
import { approval, empty } from "./parts.js";

export const heading = () => [t("pageDecisions"), t("leadDecisions")];

export async function draw(page, again) {
  const list = await api("approvals");
  const waiting = list.filter((item) => item.state === "waiting"),
    past = list.filter((item) => item.state !== "waiting");
  page.replaceChildren(
    el(
      "div",
      { className: "stack" },
      waiting.length
        ? el("div", { className: "two" }, ...waiting.map((item) => approval(item, again)))
        : empty("nothingWaiting"),
      past.length
        ? el(
            "details",
            {},
            el("summary", { textContent: `${t("history")} (${past.length})` }),
            el("div", { className: "two" }, ...past.map((item) => approval(item, again))),
          )
        : null,
    ),
  );
}
