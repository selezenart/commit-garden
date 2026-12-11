// Port of plants/sunflower.py.
import {
  BROWN, LEAF, LEAF_DARK, STEM, SUN_PETAL, SUN_SEED,
  drawFallenPetals, flowerCount, leafCount, lerpRgb, stemHeight, stemX, wilted, floorDiv,
} from "./base.js";

function leafK(i) {
  return 2 + floorDiv(14 * i, 10);
}

export function headRadius(f) {
  return f === 0 ? 0 : f <= 2 ? 1 : f <= 4 ? 2 : 3;
}

export function draw(c, view, swayPhase) {
  const { commits, wilt, lean } = view;
  const h = stemHeight(commits);
  const direction = lean !== 0 ? lean : 1;
  const sx = (k) => stemX(k, h, wilt, lean, swayPhase);
  const put = (x, y, rgb) => {
    if (y <= 39) c.set(x, y, rgb);
  };

  const stemRgb = wilted(STEM, wilt);
  for (let k = 0; k < h; k++) {
    put(sx(k), 39 - k, stemRgb);
    put(sx(k) + 1, 39 - k, stemRgb);
  }

  const droop = wilt > 0.35;
  const step = droop ? 1 : -1;
  const leafRgb = wilted(LEAF, wilt);
  const darkRgb = wilted(LEAF_DARK, wilt, true);
  for (let i = 0; i < leafCount(commits); i++) {
    const k = leafK(i);
    const d = i % 2 === 0 ? 1 : -1;
    const edge = sx(k) + (d > 0 ? 1 : 0);
    const y = 39 - k;
    put(edge + d, y, leafRgb);
    put(edge + 2 * d, y + step, leafRgb);
    put(edge + 3 * d, y + step, darkRgb);
    put(edge + 4 * d, y + 2 * step, leafRgb);
  }

  const f = flowerCount(commits);
  if (f === 0) return;
  if (wilt > 0.75) drawFallenPetals(c, Math.min(2 * f, 5), lerpRgb(SUN_PETAL, BROWN, wilt));
  const r = headRadius(f);
  let cx = sx(h - 1) + 1;
  let cy = 39 - h - r;
  if (wilt > 0.5) {
    cx += direction;
    cy += 1;
  }
  const e = r - 1;
  for (let dy = -e; dy <= e; dy++) {
    for (let dx = -e; dx <= e; dx++) put(cx + dx, cy + dy, SUN_SEED);
  }
  if (wilt <= 0.75) {
    const petal = wilted(SUN_PETAL, wilt);
    for (let dy = -r; dy <= r; dy++) {
      for (let dx = -r; dx <= r; dx++) {
        if (Math.max(Math.abs(dx), Math.abs(dy)) === r && !(r >= 2 && Math.abs(dx) === r && Math.abs(dy) === r)) {
          put(cx + dx, cy + dy, petal);
        }
      }
    }
    if (r >= 2) {
      for (const [ox, oy] of [[r + 1, 0], [-r - 1, 0], [0, r + 1], [0, -r - 1]]) put(cx + ox, cy + oy, petal);
    }
  }
}
