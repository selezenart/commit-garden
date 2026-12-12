import test from "node:test";
import assert from "node:assert/strict";
import { createToy, localDate, randomHash, DEFAULT_MESSAGE } from "../js/toy.js";
import { loadToy } from "../js/storage.js";

function mem() {
  const m = new Map();
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
           removeItem: (k) => m.delete(k) };
}
function setup(start = new Date(2026, 11, 8, 12)) {
  const clock = { t: start };
  let n = 0;
  const storage = mem();
  const mk = () => createToy({ storage, now: () => clock.t, makeHash: () => (++n).toString(16).padStart(8, "0") });
  return { clock, storage, toy: mk(), mk };
}

test("localDate and randomHash", () => {
  assert.equal(localDate(new Date(2026, 0, 5, 23, 59)), "2026-01-05");
  assert.match(randomHash(), /^[0-9a-f]{40}$/);
});

test("start evaluates days", () => {
  const { toy } = setup();
  assert.equal(toy.today(), "2026-12-08");
  assert.equal(toy.garden().lastDayEvaluated, "2026-12-07");
  assert.equal(toy.persisted(), true);
  assert.equal(toy.view().plant, "sprout");
  assert.equal(toy.status().line, "0 commits · thriving");
});

test("commit: empty message is wip, saved, sets last message", () => {
  const { toy, storage } = setup();
  const r = toy.commit("   ");
  assert.equal(r.counted, true);
  assert.equal(toy.garden().lastMessage, DEFAULT_MESSAGE);
  assert.equal(toy.garden().lastRepo, "toy");
  assert.equal(r.line, "1 commit · thriving");
  assert.equal(loadToy(storage).record.garden.commits, 1);
  assert.match(r.tooltip, /last: wip \(toy\)/);
  toy.commit("x".repeat(300));
  assert.equal([...toy.garden().lastMessage].length, 200);
});

test("3 empty days then crispy", () => {
  const { toy } = setup();
  toy.dayPasses(); toy.dayPasses();
  assert.equal(toy.garden().wilt, 0.5);
  const s3 = toy.dayPasses();
  assert.equal(toy.garden().wilt, 0.75);
  assert.match(s3.line, /crispy/);
  const s4 = toy.dayPasses();
  assert.equal(toy.garden().wilt, 1);
  assert.match(s4.line, /crispy/);
  toy.commit("fix");
  assert.equal(toy.garden().wilt, 0.5);
});

test("status line and detail", () => {
  const { toy } = setup();
  for (let i = 0; i < 7; i++) toy.commit("c" + i);
  for (let i = 0; i < 4; i++) toy.dayPasses();
  const s = toy.status();
  assert.equal(s.line, "7 commits · crispy. please commit.");
  assert.equal(s.detail.includes("crispy"), false);
  assert.equal(s.detail.split("\n")[0], "0 commits today · streak 0 days");
  assert.equal(s.tooltip.split("\n")[1], "crispy. please commit.");
});

test("replant keeps seen hashes; changePlant", () => {
  const { toy } = setup();
  toy.commit("a"); toy.commit("b");
  const seen = toy.garden().seenHashes.slice();
  toy.replant();
  assert.equal(toy.garden().commits, 0);
  assert.deepEqual(toy.garden().seenHashes, seen);
  toy.changePlant("cactus");
  assert.equal(toy.garden().plant, "cactus");
  toy.commit("c");
  const g = toy.garden();
  toy.changePlant("cactus");
  assert.equal(toy.garden(), g);
  toy.changePlant("rose");
  assert.equal(toy.garden(), g);
  toy.changePlant("sunflower");
  assert.equal(toy.view().plant, "sunflower");
  assert.equal(toy.view().commits, 0);
});

test("real date advancing + refresh wilts; reload restores", () => {
  const { toy, clock, mk } = setup();
  clock.t = new Date(2026, 11, 10, 9);
  const s = toy.refresh();
  assert.equal(toy.garden().wilt, 0.5);
  assert.equal(s.line, "0 commits · droopy and sad");
  const again = mk();
  assert.equal(again.garden().wilt, 0.5);
  assert.equal(again.today(), "2026-12-10");
});

test("works without storage", () => {
  const toy = createToy({ storage: null, now: () => new Date(2026, 0, 1, 10) });
  assert.equal(toy.persisted(), false);
  assert.equal(toy.commit("x").counted, true);
  assert.equal(toy.status().line, "1 commit · thriving");
});

test("persisted follows later save failures and recovers", () => {
  const m = new Map();
  let fail = false;
  const storage = {
    getItem: (k) => (m.has(k) ? m.get(k) : null),
    setItem: (k, v) => { if (fail && k === "commit-garden.toy") throw new Error("quota"); m.set(k, String(v)); },
    removeItem: (k) => m.delete(k),
  };
  const toy = createToy({ storage, now: () => new Date(2026, 11, 8, 12) });
  assert.equal(toy.persisted(), true);
  fail = true;
  toy.commit("a");
  assert.equal(toy.persisted(), false);
  fail = false;
  toy.commit("b");
  assert.equal(toy.persisted(), true);
});
