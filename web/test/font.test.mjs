import test from "node:test";
import assert from "node:assert/strict";
import { GLYPHS, GLYPH_H, textMask } from "../js/font.js";

test("glyphs are rectangular # and .", () => {
  for (const [ch, rows] of Object.entries(GLYPHS)) {
    assert.equal(rows.length, GLYPH_H, ch);
    for (const r of rows) assert.match(r, /^[#.]+$/, ch), assert.equal(r.length, rows[0].length, ch);
  }
});

test("textMask Commit garden", () => {
  const t = "Commit garden";
  const m = textMask(t);
  const sum = Array.from(t).reduce((s, c) => s + GLYPHS[c][0].length, 0) + t.length - 1;
  assert.equal(m.h, 9);
  assert.equal(m.w, sum);
  assert.equal(m.bits.length, m.w * m.h);
  assert.ok(m.bits.every((b) => b === 0 || b === 1));
  assert.ok(m.bits.some((b) => b === 1));
});

test("unknown char is a 3 px space", () => {
  const m = textMask("?");
  assert.equal(m.w, 3);
  assert.ok(m.bits.every((b) => b === 0));
  assert.equal(textMask("").w, 0);
});

test("i has a dot separated from the stem", () => {
  const i = GLYPHS.i;
  assert.match(i[0], /#/);
  assert.match(i[1], /^\.+$/);
  assert.match(i[2], /#/);
});
