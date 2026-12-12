// Port of src/commit_garden/plants/base.py. Pure: no clock, no randomness, no DOM.
export { stemHeight, leafCount, flowerCount } from "../model.js";

export const SIZE = 48;

export const RIM = 0xc56a45;
export const BODY = 0xa0553a;
export const BASE = 0x85452c;
export const SOIL = 0x4a2e1c;
export const BROWN = 0x8a6a3c;
export const BROWN_DARK = 0x5a462b;
export const STEM = 0x58b548;
export const LEAF = 0x6fd35b;
export const LEAF_DARK = 0x3f9a3a;
export const PETAL = 0xff8fc7;
export const CENTER = 0xffd84a;
export const CACTUS = 0x5fae4f;
export const CACTUS_DARK = 0x3d7f36;
export const SPINE = 0xe8f0c8;
export const SUN_PETAL = 0xffcf3a;
export const SUN_SEED = 0x6b4423;
export const FERN = 0x5cc26a;
export const FERN_DARK = 0x2f8a45;
export const FIDDLE = 0xa6e08a;

export const FALLEN_SPOTS = [[14, 47], [30, 47], [33, 47], [12, 47], [16, 46]];

export class Canvas {
  constructor() {
    this.pixels = new Int32Array(SIZE * SIZE).fill(-1);
  }
  set(x, y, rgb) {
    if (x >= 0 && x < SIZE && y >= 0 && y < SIZE) this.pixels[y * SIZE + x] = rgb & 0xffffff;
  }
  get(x, y) {
    if (x >= 0 && x < SIZE && y >= 0 && y < SIZE) return this.pixels[y * SIZE + x];
    return -1;
  }
}

export function floorDiv(a, b) {
  return Math.floor(a / b);
}

export function roundHalfUp(x) {
  return Math.floor(x + 0.5);
}

export function lerpRgb(a, b, t) {
  t = Math.max(0.0, Math.min(1.0, t));
  let out = 0;
  for (const shift of [16, 8, 0]) {
    const ca = (a >> shift) & 0xff;
    const cb = (b >> shift) & 0xff;
    out |= (Math.floor(ca + (cb - ca) * t + 0.5) & 0xff) << shift;
  }
  return out;
}

export function drawPot(c) {
  c.set(15, 40, RIM);
  c.set(32, 40, RIM);
  for (let x = 16; x < 32; x++) c.set(x, 40, SOIL);
  for (let x = 15; x < 33; x++) c.set(x, 41, RIM);
  for (let y = 42; y < 47; y++) for (let x = 17; x < 31; x++) c.set(x, y, BODY);
  for (let x = 17; x < 31; x++) c.set(x, 47, BASE);
}

export function drawFallenPetals(c, count, rgb) {
  const n = Math.max(0, Math.min(count, FALLEN_SPOTS.length));
  for (const [x, y] of FALLEN_SPOTS.slice(0, n)) c.set(x, y, rgb);
}

export function swayOffset(k, h, phase) {
  if (phase <= 0 || phase >= 1 || h <= 0) return 0;
  const amp = 2 * Math.sin(2 * Math.PI * phase) * (1 - phase);
  const u = Math.max(0.0, (k - 0.4 * h) / (0.6 * h));
  return roundHalfUp(amp * u);
}

export function bendOffset(k, h, wilt) {
  if (wilt <= 0.5 || h <= 0) return 0;
  const s = h - Math.max(2, floorDiv(h + 2, 3));
  if (k < s || h === s) return 0;
  return 1 + floorDiv((k - s) * 2, h - s);
}

export function leanOffset(k, h, lean) {
  return k >= floorDiv(2 * h, 3) ? lean : 0;
}

export function stemX(k, h, wilt, lean, phase) {
  const direction = lean !== 0 ? lean : 1;
  return 24 + direction * bendOffset(k, h, wilt) + swayOffset(k, h, phase) + leanOffset(k, h, lean);
}

export function wilted(rgb, wilt, dark = false) {
  return lerpRgb(rgb, dark ? BROWN_DARK : BROWN, wilt);
}

export function plusShape(x, y) {
  return [[x, y - 1], [x + 1, y], [x, y + 1], [x - 1, y]];
}
