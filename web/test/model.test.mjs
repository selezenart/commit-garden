import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import * as M from "../js/model.js";

function deepFreeze(o) {
  if (o && typeof o === "object" && !Object.isFrozen(o)) { Object.freeze(o); Object.values(o).forEach(deepFreeze); }
  return o;
}
const clone = (x) => JSON.parse(JSON.stringify(x));

test("helpers", () => {
  assert.equal(M.addDays("2026-02-28", 1), "2026-03-01");
  assert.equal(M.addDays("2026-03-29", 1), "2026-03-30");
  assert.equal(M.stemHeight(0), 5);
  assert.equal(M.stemHeight(30), 30);
  assert.equal(M.leafCount(20), 14);
  assert.equal(M.flowerCount(26), 5);
  assert.equal(M.healthWord(0.74), "droopy and sad");
  assert.equal(M.healthWord(0.75), "crispy. please commit.");
});

test("inputs are never mutated", () => {
  const g = deepFreeze({ ...M.freshGarden(), lastDayEvaluated: "2026-01-01" });
  const c = { hash: "abc1234", day: "2026-01-03", message: "m", repo: "r" };
  const e = M.evaluateDays(g, "2026-01-05");
  const a = M.applyCommit(deepFreeze(e), c);
  const long = M.applyCommit(deepFreeze(a.garden), { ...c, hash: "abc12345" });
  M.replant(deepFreeze(a.garden), "2026-01-06");
  M.changePlant(deepFreeze(a.garden), "fern", "2026-01-06");
  M.plantView(a.garden); M.tooltipText(a.garden, "2026-01-03"); M.streak(a.garden, "2026-01-03");
  assert.equal(long.counted, false);
  assert.deepEqual(long.garden.seenHashes, ["abc12345"]);
});

function snapshot(g, today, counted) {
  const keys = Object.keys(g.dayCounts).sort();
  return {
    counted, commits: g.commits, wilt: g.wilt, lastDayEvaluated: g.lastDayEvaluated, plant: g.plant,
    lastMessage: g.lastMessage, lastRepo: g.lastRepo,
    dayCountsLen: keys.length, dayCountsTail: keys.slice(-5).map((k) => [k, g.dayCounts[k]]),
    seenLen: g.seenHashes.length, seenTail: g.seenHashes.slice(-3),
    commitsToday: M.commitsToday(g, today), streak: M.streak(g, today), health: M.healthWord(g.wilt),
    stemHeight: M.stemHeight(g.commits), leafCount: M.leafCount(g.commits),
    flowerCount: M.flowerCount(g.commits), view: M.plantView(g, 0), tooltip: M.tooltipText(g, today),
  };
}

const url = new URL("./fixtures/model.json", import.meta.url);
const fixture = fs.existsSync(url) ? JSON.parse(fs.readFileSync(url, "utf8")) : null;

test("model.json fixture exists", () => {
  assert.ok(fixture, "web/test/fixtures/model.json missing (T15)");
});

for (const sc of fixture ? fixture.scenarios : []) {
  test(`scenario ${sc.name}`, () => {
    let g = deepFreeze(clone(sc.start));
    assert.equal(sc.steps.length, sc.expect.length);
    sc.steps.forEach((st, i) => {
      let counted = null;
      if (st.op === "evaluate") g = M.evaluateDays(g, st.today, fixture.wilt_per_day);
      else if (st.op === "commit") {
        const r = M.applyCommit(g, { hash: st.hash, day: st.day, message: st.message, repo: st.repo });
        g = r.garden; counted = r.counted;
      } else if (st.op === "replant") g = M.replant(g, st.today);
      else if (st.op === "change_plant") g = M.changePlant(g, st.plant, st.today);
      else assert.fail(`unknown op ${st.op}`);
      deepFreeze(g);
      assert.deepEqual(snapshot(g, st.today, counted), sc.expect[i], `${sc.name} step ${i} (${st.op})`);
    });
  });
}
