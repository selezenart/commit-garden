// localStorage persistence for the toy. Never throws; bad data falls back field by field.
import { PLANTS, MAX_SEEN, MAX_DAYS, freshGarden, round6 } from "./model.js";

export const STORAGE_KEY = "commit-garden.toy";
export const STORAGE_VERSION = 1;
const PROBE_KEY = "commit-garden.probe";
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const HASH = /^[0-9a-f]{7,40}$/;

function isIso(s) {
  if (typeof s !== "string" || !ISO.test(s)) return false;
  const [y, m, d] = s.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d));
  return t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d;
}

function cut(s) { return typeof s === "string" ? [...s].slice(0, 200).join("") : ""; }
function isObj(x) { return x !== null && typeof x === "object" && !Array.isArray(x); }

export function sanitizeGarden(raw) {
  const g = freshGarden();
  if (!isObj(raw)) return g;
  if (PLANTS.includes(raw.plant)) g.plant = raw.plant;
  if (Number.isSafeInteger(raw.commits) && raw.commits >= 0) g.commits = raw.commits;
  if (typeof raw.wilt === "number" && Number.isFinite(raw.wilt)) {
    g.wilt = round6(Math.min(1, Math.max(0, raw.wilt)));
  }
  if (isIso(raw.lastDayEvaluated)) g.lastDayEvaluated = raw.lastDayEvaluated;
  if (isObj(raw.dayCounts)) {
    const keys = Object.keys(raw.dayCounts)
      .filter((k) => isIso(k) && Number.isSafeInteger(raw.dayCounts[k]) && raw.dayCounts[k] > 0)
      .sort().slice(-MAX_DAYS);
    for (const k of keys) g.dayCounts[k] = raw.dayCounts[k];
  }
  if (Array.isArray(raw.seenHashes)) {
    g.seenHashes = raw.seenHashes.filter((h) => typeof h === "string" && HASH.test(h)).slice(-MAX_SEEN);
  }
  g.lastMessage = cut(raw.lastMessage);
  g.lastRepo = cut(raw.lastRepo);
  return g;
}

function fresh(persisted) {
  return { record: { garden: freshGarden(), dayOffset: 0 }, persisted };
}

function probe(storage) {
  if (!storage) return false;
  try {
    storage.setItem(PROBE_KEY, "1");
    storage.removeItem(PROBE_KEY);
    return true;
  } catch { return false; }
}

export function loadToy(storage) {
  const persisted = probe(storage);
  if (!storage) return fresh(false);
  let text;
  try { text = storage.getItem(STORAGE_KEY); } catch { return fresh(persisted); }
  if (typeof text !== "string") return fresh(persisted);
  let data;
  try { data = JSON.parse(text); } catch { return fresh(persisted); }
  if (!isObj(data) || data.v !== STORAGE_VERSION) return fresh(persisted);
  const off = data.dayOffset;
  const dayOffset = Number.isInteger(off) && off >= 0 && off <= 100000 ? off : 0;
  return { record: { garden: sanitizeGarden(data.garden), dayOffset }, persisted };
}

export function saveToy(storage, record) {
  if (!storage) return false;
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(
      { v: STORAGE_VERSION, garden: record.garden, dayOffset: record.dayOffset }));
    return true;
  } catch { return false; }
}
