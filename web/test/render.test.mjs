import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { render } from "../js/render/index.js";
import { Canvas } from "../js/render/base.js";

const ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";
const FIXTURE = fileURLToPath(new URL("./fixtures/render.json", import.meta.url));
const V = (plant, commits = 7, wilt = 0, lean = 0) => ({ plant, commits, wilt, lean });

function diff(canvas, fx, size) {
  const bad = [];
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const ch = fx.rows[y][x];
      const want = ch === "." ? -1 : parseInt(fx.palette[ALPHABET.indexOf(ch)], 16);
      const got = canvas.get(x, y);
      if (got !== want) bad.push({ x, y, want, got });
    }
  }
  return bad;
}

test("fixture cases are pixel-identical", { skip: !existsSync(FIXTURE) && "fixtures/render.json missing" }, () => {
  const data = JSON.parse(readFileSync(FIXTURE, "utf8"));
  assert.equal(data.size, 48);
  assert.ok(data.cases.length > 0);
  for (const cs of data.cases) {
    const bad = diff(render(cs.view, cs.phase), cs, data.size);
    assert.equal(bad.length, 0, `${cs.name}: ${bad.length} pixels differ, first 5: ${JSON.stringify(bad.slice(0, 5))}`);
  }
});

test("unknown species renders as sprout", () => {
  const a = render(V("nope", 14, 0.4), 0.5);
  const b = render(V("sprout", 14, 0.4), 0.5);
  assert.deepEqual(a.pixels, b.pixels);
});

test("two renders are identical", () => {
  for (const p of ["sprout", "cactus", "sunflower", "fern"]) {
    assert.deepEqual(render(V(p, 30, 0.6, -1), 0.5).pixels, render(V(p, 30, 0.6, -1), 0.5).pixels);
  }
});

test("Canvas.set ignores out-of-bounds", () => {
  const c = new Canvas();
  c.set(-1, 0, 1); c.set(0, -1, 1); c.set(48, 0, 1); c.set(0, 48, 1);
  assert.ok(c.pixels.every((p) => p === -1));
  c.set(47, 47, 0x1234567);
  assert.equal(c.get(47, 47), 0x234567);
  assert.equal(c.get(99, 99), -1);
});
