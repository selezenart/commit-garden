import test from "node:test";
import assert from "node:assert/strict";
import {
  SCENE_W, SCENE_H, PLANT_X, PLANT_Y, SKY_TOP, SKY_BOTTOM, GROUND, STAR, STARS,
  composeScene, fitScale, lerpRgb, sceneColor,
} from "../js/scene.js";

const empty = { get: () => -1 };
const px = (d, x, y) => { const i = (y * SCENE_W + x) * 4; return (d[i] << 16) | (d[i + 1] << 8) | d[i + 2]; };

test("size and alpha", () => {
  const d = composeScene(empty);
  assert.equal(d.length, 64 * 56 * 4);
  for (let i = 3; i < d.length; i += 4) assert.equal(d[i], 255);
});

test("sky, ground, stars", () => {
  const d = composeScene(empty);
  assert.equal(px(d, 0, 0), SKY_TOP);
  assert.equal(px(d, 63, 51), SKY_BOTTOM);
  for (let y = 52; y < 56; y++) assert.equal(px(d, 30, y), GROUND);
  for (const [x, y] of STARS) assert.equal(px(d, x, y), STAR);
  assert.equal(px(d, 1, 1), sceneColor(1, 1));
  assert.equal(lerpRgb(0x000000, 0xfefefe, 0.5), 0x7f7f7f);
});

test("plant overwrites, transparent does not", () => {
  const plant = { get: (x, y) => (x === 3 && y === 5 ? 0x123456 : x === 4 && y === 5 ? -1 : -1) };
  const d = composeScene(plant);
  assert.equal(px(d, PLANT_X + 3, PLANT_Y + 5), 0x123456);
  assert.equal(px(d, PLANT_X + 4, PLANT_Y + 5), sceneColor(PLANT_X + 4, PLANT_Y + 5));
  assert.equal(px(d, PLANT_X + 47, PLANT_Y + 47), SKY_BOTTOM);
});

test("fitScale", () => {
  assert.equal(fitScale(336, 500, 3), 15);
  assert.equal(fitScale(336, 500, 1), 5);
  assert.equal(fitScale(20, 20, 1), 1);
  assert.equal(fitScale(1000, 300, 2), 10);
  for (const [w, h] of [[336, 500], [411, 700], [800, 640]]) {
    const n = fitScale(w, h, 1.5);
    assert.ok(Number.isInteger(n) && n >= 1);
    assert.ok(n * SCENE_W <= w * 1.5 && n * SCENE_H <= h * 1.5);
  }
});
