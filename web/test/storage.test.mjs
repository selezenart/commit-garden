import test from "node:test";
import assert from "node:assert/strict";
import { STORAGE_KEY, loadToy, saveToy, sanitizeGarden } from "../js/storage.js";
import { freshGarden } from "../js/model.js";

function mem(initial) {
  const m = new Map(initial ? [[STORAGE_KEY, initial]] : []);
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
           removeItem: (k) => m.delete(k), m };
}
const FRESH = { garden: freshGarden(), dayOffset: 0 };
const good = { plant: "fern", commits: 3, wilt: 0.5, lastDayEvaluated: "2026-12-10",
  dayCounts: { "2026-12-09": 2 }, seenHashes: ["abcdef1"], lastMessage: "hi", lastRepo: "toy" };
const withGarden = (patch) => JSON.stringify({ v: 1, garden: { ...good, ...patch }, dayOffset: 2 });

test("unusable storage gives a fresh record", () => {
  assert.deepEqual(loadToy(null), { record: FRESH, persisted: false });
  const th = { getItem() { throw new Error("x"); }, setItem() { throw new Error("x"); }, removeItem() {} };
  assert.deepEqual(loadToy(th), { record: FRESH, persisted: false });
  const getOnly = { getItem() { throw new Error("x"); }, setItem() {}, removeItem() {} };
  assert.deepEqual(loadToy(getOnly), { record: FRESH, persisted: true });
  const setThrows = { getItem: () => null, setItem() { throw new Error("q"); }, removeItem() {} };
  assert.equal(loadToy(setThrows).persisted, false);
});

test("missing key, bad JSON, wrong version, non-object", () => {
  assert.deepEqual(loadToy(mem()), { record: FRESH, persisted: true });
  for (const bad of ["{nope", JSON.stringify({ v: 2, garden: good, dayOffset: 1 }), "[]", "5", "null", '"s"']) {
    assert.deepEqual(loadToy(mem(bad)), { record: FRESH, persisted: true }, bad);
  }
});

test("each invalid field falls back alone", () => {
  const cases = [
    [{ plant: "rose" }, { plant: null }], [{ plant: 5 }, { plant: null }],
    [{ commits: "3" }, { commits: 0 }], [{ commits: -1 }, { commits: 0 }], [{ commits: 1.5 }, { commits: 0 }],
    [{ wilt: 7 }, { wilt: 1 }], [{ wilt: -2 }, { wilt: 0 }], [{ wilt: "x" }, { wilt: 0 }], [{ wilt: null }, { wilt: 0 }],
    [{ lastDayEvaluated: "2026-02-30" }, { lastDayEvaluated: null }],
    [{ lastDayEvaluated: 5 }, { lastDayEvaluated: null }],
    [{ dayCounts: [] }, { dayCounts: {} }],
    [{ dayCounts: { "2026-02-30": 1, "2026-12-01": 0, "2026-12-02": -1, "2026-12-03": 1.5, "2026-12-04": 2 } },
     { dayCounts: { "2026-12-04": 2 } }],
    [{ seenHashes: "abc" }, { seenHashes: [] }],
    [{ seenHashes: ["ABCDEF1", "abcde", "abcdef1", 5, "g".repeat(8), "a".repeat(41)] }, { seenHashes: ["abcdef1"] }],
    [{ lastMessage: 5, lastRepo: null }, { lastMessage: "", lastRepo: "" }],
  ];
  for (const [patch, want] of cases) {
    const g = loadToy(mem(withGarden(patch))).record.garden;
    assert.deepEqual(g, { ...good, ...want }, JSON.stringify(patch));
  }
  assert.equal(loadToy(mem(JSON.stringify({ v: 1, garden: "x", dayOffset: 0 }))).record.garden.commits, 0);
});

test("limits: 600 hashes, 450 days, 300-char message, dayOffset", () => {
  const hashes = Array.from({ length: 600 }, (_, i) => i.toString(16).padStart(8, "0"));
  const g = sanitizeGarden({ seenHashes: hashes });
  assert.equal(g.seenHashes.length, 500);
  assert.equal(g.seenHashes[0], hashes[100]);
  const dc = {};
  for (let i = 0; i < 450; i++) dc[new Date(Date.UTC(2025, 0, 1 + i)).toISOString().slice(0, 10)] = 1;
  const days = Object.keys(sanitizeGarden({ dayCounts: dc }).dayCounts);
  assert.equal(days.length, 400);
  assert.equal(days[399], Object.keys(dc)[449]);
  assert.equal([...sanitizeGarden({ lastMessage: "😀".repeat(300) }).lastMessage].length, 200);
  for (const [off, want] of [[-1, 0], [1.5, 0], [100001, 0], ["3", 0], [100000, 100000], [7, 7]]) {
    const s = mem(JSON.stringify({ v: 1, garden: good, dayOffset: off }));
    assert.equal(loadToy(s).record.dayOffset, want);
  }
});

test("saveToy and round trip", () => {
  assert.equal(saveToy(null, FRESH), false);
  const q = { setItem() { throw new Error("QuotaExceededError"); } };
  assert.equal(saveToy(q, FRESH), false);
  const s = mem();
  const rec = { garden: sanitizeGarden(good), dayOffset: 4 };
  assert.equal(saveToy(s, rec), true);
  assert.deepEqual(loadToy(s).record, rec);
});
