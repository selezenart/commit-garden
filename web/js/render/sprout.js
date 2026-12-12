// Port of plants/sprout.py.
import {
  BROWN, CENTER, LEAF, LEAF_DARK, PETAL, STEM,
  drawFallenPetals, flowerCount, leafCount, lerpRgb, plusShape, stemHeight, stemX, wilted, floorDiv,
} from "./base.js";

export const FLOWER_LEAVES = [8, 5, 10, 3];

function leafK(i) {
  return 2 + floorDiv(14 * i, 10);
}

export function draw(c, view, swayPhase) {
  const { commits, wilt, lean } = view;
  const h = stemHeight(commits);
  const sx = (k) => stemX(k, h, wilt, lean, swayPhase);

  const stemRgb = wilted(STEM, wilt);
  for (let k = 0; k < h; k++) c.set(sx(k), 39 - k, stemRgb);

  const droop = wilt > 0.35;
  const leafRgb = wilted(LEAF, wilt);
  const darkRgb = wilted(LEAF_DARK, wilt, true);
  const tips = new Map();
  for (let i = 0; i < leafCount(commits); i++) {
    const k = leafK(i);
    const d = i % 2 === 0 ? 1 : -1;
    const x = sx(k);
    const y = 39 - k;
    const step = droop ? 1 : -1;
    c.set(x + d, y, leafRgb);
    c.set(x + 2 * d, y + step, darkRgb);
    c.set(x + 3 * d, y + 2 * step, leafRgb);
    tips.set(i, [x + 3 * d, y + 2 * step, d]);
  }

  const f = flowerCount(commits);
  if (f > 0 && wilt <= 0.75) {
    const petal = wilted(PETAL, wilt);
    const centre = wilted(CENTER, wilt);
    const spots = [[sx(h - 1), 39 - h]];
    for (let j = 1; j < 5; j++) {
      if (f > j && tips.has(FLOWER_LEAVES[j - 1])) {
        const [tx, ty, d] = tips.get(FLOWER_LEAVES[j - 1]);
        spots.push([tx + d, ty - 1]);
      }
    }
    for (const [fx, fy] of spots) {
      for (const [px, py] of plusShape(fx, fy)) c.set(px, py, petal);
      c.set(fx, fy, centre);
    }
  } else if (f > 0) {
    drawFallenPetals(c, Math.min(2 * f, 5), lerpRgb(PETAL, BROWN, wilt));
  }
}
