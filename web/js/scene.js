// Scene around the plant: night sky, ground, stars. Pure functions, no DOM.
export const SCENE_W = 64, SCENE_H = 56;
export const PLANT_X = 8, PLANT_Y = 4;
export const SKY_TOP = 0x2f3d66, SKY_BOTTOM = 0x3a2b4e, GROUND = 0x261f33, STAR = 0xe8e0ff;
export const STARS = [[6, 1], [40, 2], [29, 4], [3, 8], [16, 6], [23, 12], [11, 14], [46, 16], [58, 15], [52, 5]];
const SKY_LAST = 51;
const PLANT_SIZE = 48;

export function lerpRgb(a, b, t) {
  let out = 0;
  for (const shift of [16, 8, 0]) {
    const ca = (a >> shift) & 255, cb = (b >> shift) & 255;
    out |= Math.round(ca + (cb - ca) * t) << shift;
  }
  return out;
}

/** Background colour at a scene pixel (no plant). */
export function sceneColor(x, y) {
  if (y > SKY_LAST) return GROUND;
  for (const [sx, sy] of STARS) if (sx === x && sy === y) return STAR;
  return lerpRgb(SKY_TOP, SKY_BOTTOM, y / SKY_LAST);
}

/** RGBA bytes, SCENE_W*SCENE_H*4, alpha 255. `plant.get(x, y)` -> -1 or 0xRRGGBB. */
export function composeScene(plant) {
  const data = new Uint8ClampedArray(SCENE_W * SCENE_H * 4);
  for (let y = 0; y < SCENE_H; y++) {
    for (let x = 0; x < SCENE_W; x++) {
      let c = sceneColor(x, y);
      const px = x - PLANT_X, py = y - PLANT_Y;
      if (px >= 0 && py >= 0 && px < PLANT_SIZE && py < PLANT_SIZE) {
        const p = plant.get(px, py);
        if (p >= 0) c = p;
      }
      const i = (y * SCENE_W + x) * 4;
      data[i] = (c >> 16) & 255;
      data[i + 1] = (c >> 8) & 255;
      data[i + 2] = c & 255;
      data[i + 3] = 255;
    }
  }
  return data;
}

/** Device pixels per scene pixel (integer >= 1). */
export function fitScale(availCssW, availCssH, dpr) {
  const n = Math.floor(Math.min((availCssW * dpr) / SCENE_W, (availCssH * dpr) / SCENE_H));
  return Math.max(1, Number.isFinite(n) ? n : 1);
}
