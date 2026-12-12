// Port of render.py: pot, then the species; unknown species draws as sprout.
import { Canvas, drawPot } from "./base.js";
import * as sprout from "./sprout.js";
import * as cactus from "./cactus.js";
import * as sunflower from "./sunflower.js";
import * as fern from "./fern.js";

const DRAWERS = { sprout: sprout.draw, cactus: cactus.draw, sunflower: sunflower.draw, fern: fern.draw };

export function render(view, swayPhase = 0) {
  const c = new Canvas();
  drawPot(c);
  const draw = Object.prototype.hasOwnProperty.call(DRAWERS, view.plant) ? DRAWERS[view.plant] : sprout.draw;
  draw(c, view, swayPhase);
  return c;
}
