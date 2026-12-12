// DOM-free toy controller: model + storage + the toy's own clock (real local date + dayOffset).
import { addDays, applyCommit, changePlant, evaluateDays, healthWord, plantView, replant,
         tooltipText } from "./model.js";
import { loadToy, saveToy } from "./storage.js";

export const TOY_REPO = "toy";
export const DEFAULT_MESSAGE = "wip";

export function localDate(d) {
  const p = (v, w) => String(v).padStart(w, "0");
  return `${p(d.getFullYear(), 4)}-${p(d.getMonth() + 1, 2)}-${p(d.getDate(), 2)}`;
}

export function randomHash() {
  const b = new Uint8Array(20);
  globalThis.crypto.getRandomValues(b);
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}

export function createToy({ storage = null, now = () => new Date(), makeHash = randomHash } = {}) {
  const loaded = loadToy(storage);
  let garden = loaded.record.garden;
  let dayOffset = loaded.record.dayOffset;
  let persisted = loaded.persisted;

  const today = () => addDays(localDate(now()), dayOffset);
  const save = () => { persisted = saveToy(storage, { garden, dayOffset }); };
  const status = () => {
    const g = garden, n = g.commits;
    const tip = tooltipText(g, today());
    const lines = tip.split("\n");
    lines.splice(1, 1);
    return { line: `${n} commit${n === 1 ? "" : "s"} · ${healthWord(g.wilt)}`,
             detail: lines.join("\n"), tooltip: tip };
  };
  const refresh = () => {
    const next = evaluateDays(garden, today());
    if (next !== garden) { garden = next; save(); }
    return status();
  };

  garden = evaluateDays(garden, today());
  save();

  return {
    today, garden: () => garden, persisted: () => persisted,
    view: () => plantView(garden, 0),
    refresh, status,
    commit(message) {
      let msg = String(message ?? "").trim();
      if (msg === "") msg = DEFAULT_MESSAGE;
      msg = [...msg].slice(0, 200).join("");
      refresh();
      const r = applyCommit(garden, { hash: makeHash(), day: today(), message: msg, repo: TOY_REPO });
      garden = r.garden;
      save();
      return { ...status(), counted: r.counted };
    },
    dayPasses() {
      dayOffset += 1;
      garden = evaluateDays(garden, today());
      save();
      return status();
    },
    replant() { garden = replant(garden, today()); save(); return status(); },
    changePlant(name) {
      if (name === (garden.plant || "sprout")) return status();
      const next = changePlant(garden, name, today());
      if (next === garden) return status();
      garden = next; save();
      return status();
    },
  };
}
