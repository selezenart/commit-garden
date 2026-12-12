// Port of plants/cactus.py.
import {
  BROWN, CACTUS, CACTUS_DARK, CENTER, PETAL, SPINE,
  drawFallenPetals, flowerCount, leafCount, lerpRgb, stemX, wilted, floorDiv,
} from "./base.js";

export function bodyHeight(commits) {
  return Math.min(4 + commits, 26);
}

export function draw(c, view, swayPhase) {
  const { commits, wilt, lean } = view;
  const hc = bodyHeight(commits);
  const body = wilted(CACTUS, wilt);
  const shade = wilted(CACTUS_DARK, wilt, true);
  const sx = (k) => stemX(k, hc, wilt, lean, swayPhase);
  const put = (x, y, rgb) => {
    if (y <= 39) c.set(x, y, rgb);
  };

  for (let k = 0; k < hc; k++) {
    const x = sx(k);
    const y = 39 - k;
    if (k === hc - 1 && hc >= 3) {
      put(x, y, body);
      continue;
    }
    put(x - 1, y, shade);
    put(x, y, body);
    put(x + 1, y, body);
  }

  for (let i = 0; i < leafCount(commits); i++) {
    const k = 1 + floorDiv(3 * i, 2);
    if (k >= hc - 1) continue;
    const side = i % 2 === 0 ? 1 : -1;
    put(sx(k) + (side > 0 ? 2 : -2), 39 - k, SPINE);
  }

  const droop = wilt > 0.35;
  const armTips = [];
  const arms = [[1, floorDiv(hc, 3)], [-1, floorDiv(hc, 2)]];
  for (let n = 0; n < arms.length; n++) {
    const [side, k] = arms[n];
    if (n >= Math.min(floorDiv(commits, 4), 2)) break;
    const edge = sx(k) + (side > 0 ? 1 : -1);
    const y = 39 - k;
    for (const ox of [1, 2]) {
      for (const oy of [0, -1]) put(edge + ox * side, y + oy, body);
    }
    for (let j = 0; j < 3; j++) {
      const yy = droop ? y + 1 + j : y - 2 - j;
      put(edge + 2 * side, yy, body);
      put(edge + 3 * side, yy, shade);
    }
    armTips.push([edge + 2 * side, droop ? y + 4 : y - 5, side]);
  }

  const f = flowerCount(commits);
  if (f > 0 && wilt <= 0.75) {
    const petal = wilted(PETAL, wilt);
    const centre = wilted(CENTER, wilt);
    const topX = sx(hc - 1);
    const topY = 40 - hc;
    const spots = [[topX, topY - 2]];
    if (f > 1 && armTips.length > 0) {
      spots.push([armTips[0][0] + (armTips[0][2] > 0 ? 0 : -1), armTips[0][1]]);
    }
    if (f > 2 && armTips.length > 1) {
      spots.push([armTips[1][0] + (armTips[1][2] > 0 ? 0 : -1), armTips[1][1]]);
    }
    if (f > 3) spots.push([topX - 2, topY - 1]);
    if (f > 4) spots.push([topX + 2, topY - 1]);
    for (const [bx, by] of spots) {
      put(bx, by, petal);
      put(bx + 1, by, petal);
      put(bx, by + 1, petal);
      put(bx + 1, by + 1, centre);
    }
  } else if (f > 0) {
    drawFallenPetals(c, Math.min(2 * f, 5), lerpRgb(PETAL, BROWN, wilt));
  }
}
