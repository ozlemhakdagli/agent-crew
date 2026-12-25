// One open line to the server. It says who is working on what, wherever the user is.

import { api } from "./common.js";

const listeners = [];
export const working = new Map(); // agent -> { title, run, kind, subject }
export const listen = (listener) => listeners.push(listener);

const wait = (time) => new Promise((done) => setTimeout(done, time));

function take(event) {
  if (event.type === "step") {
    if (event.state === "running") working.set(event.agent, event);
    else working.delete(event.agent);
  }
  if (event.type === "run" && !["queued", "running"].includes(event.state)) {
    for (const [agent, step] of working) if (step.run === event.run) working.delete(agent);
  }
}

export async function connect() {
  let last = 0;
  for (;;) {
    try {
      const news = await api(`activity?after=${last}&wait=${last ? 20 : 0}`);
      const lost = last && news.last < last;
      news.events.forEach(take);
      if (last && (news.events.length || lost)) for (const listener of listeners) listener(news.events);
      last = news.last;
    } catch {
      working.clear();
      last = 0;
      await wait(3000);
      for (const listener of listeners) listener([]);
    }
  }
}
