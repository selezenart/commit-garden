// Port of plants/fern.py.
import {
  BROWN, FERN, FERN_DARK, FIDDLE,
  bendOffset, drawFallenPetals, flowerCount, leafCount, leanOffset, lerpRgb, roundHalfUp, swayOffset, wilted, floorDiv,
} from "./base.js";

export const DIRS = [[0, -1], [1, -1], [-1, -1], [2, -1], [-2, -1], [1, -2], [-1, -2], [3, -1]];
export const SCALES = [100, 90, 90, 75, 75, 85, 85, 60];

export function frondCount(commits) {
  return 1 + floorDiv(leafCount(commits), 2);
}

export function frondLength(commits, j) {
  return floorDiv(Math.min(4 + commits, 22) * SCALES[j], 100);
}

/** Rachis pixels [x, y, steep] of frond j, steps 1..length, offsets applied. */
export function frondPixels(j, length, wilt, lean, phase) {
  const [dx, dy] = DIRS[j];
  const m = Math.max(Math.abs(dx), Math.abs(dy));
  const outward = dx !== 0 ? (dx > 0 ? 1 : -1) : lean !== 0 ? lean : 1;
  const droop = wilt > 0.35;
  const third = floorDiv(2 * length + 2, 3);
  let x = 24;
  let y = 39;
  const out = [];
  for (let s = 1; s <= length; s++) {
    if (s <= third) {
      x = 24 + roundHalfUp((s * dx) / m);
      y = 39 + roundHalfUp((s * dy) / m);
    } else if (droop) {
      x += outward;
      y += 1;
    } else {
      x += dx !== 0 && s % 2 === 0 ? outward : 0;
      y -= 1;
    }
    let off = swayOffset(s, length, phase) + leanOffset(s, length, lean);
    if (j === 0) off += (lean !== 0 ? lean : 1) * bendOffset(s - 1, length, wilt);
    out.push([x + off, y, Math.abs(dy) >= Math.abs(dx)]);
  }
  return out;
}

export function draw(c, view, swayPhase) {
  const { commits, wilt, lean } = view;
  const fc = frondCount(commits);
  const put = (x, y, rgb) => {
    if (y <= 39) c.set(x, y, rgb);
  };

  const leaflet = wilted(FERN, wilt);
  const rachis = wilted(FERN_DARK, wilt, true);
  const fronds = [];
  for (let j = 0; j < fc; j++) fronds.push(frondPixels(j, frondLength(commits, j), wilt, lean, swayPhase));
  for (const px of fronds) {
    px.forEach(([x, y, steep], idx) => {
      const s = idx + 1;
      if (s % 2 === 0 && s < px.length) {
        if (steep) {
          put(x - 1, y, leaflet);
          put(x + 1, y, leaflet);
        } else {
          put(x, y - 1, leaflet);
          put(x, y + 1, leaflet);
        }
      }
    });
  }
  for (const px of fronds) for (const [x, y] of px) put(x, y, rachis);

  const f = flowerCount(commits);
  if (f > 0 && wilt <= 0.75) {
    const light = wilted(FIDDLE, wilt);
    for (let j = 0; j < Math.min(f, fc); j++) {
      const last = fronds[j][fronds[j].length - 1];
      const tx = last[0];
      const ty = last[1];
      const by = wilt > 0.35 ? ty + 1 : ty - 2;
      put(tx, by, light);
      put(tx + 1, by, light);
      put(tx + 1, by + 1, light);
      put(tx, by + 1, rachis);
    }
  } else if (f > 0) {
    drawFallenPetals(c, Math.min(2 * f, 5), lerpRgb(FIDDLE, BROWN, wilt));
  }
}
