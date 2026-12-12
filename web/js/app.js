// DOM wiring only: all rules live in toy.js, model.js, render/, scene.js.
import { createToy } from "./toy.js";
import { render } from "./render/index.js";
import { composeScene, fitScale, SCENE_W, SCENE_H } from "./scene.js";
import { textMask } from "./font.js";

const SWAY_MS = 300;
const TITLE_INK = [0xf3, 0xea, 0xd8];

function safeLocalStorage(win) {
  try { return win.localStorage || null; } catch (e) { return null; }
}

export function start(doc = document, win = window) {
  const $ = (id) => doc.getElementById(id);
  const stage = $("stage"), wrap = $("stage-wrap"), title = $("title");
  const toy = createToy({ storage: safeLocalStorage(win) });
  const off = doc.createElement("canvas");
  off.width = SCENE_W; off.height = SCENE_H;
  const offCtx = off.getContext("2d");
  let phase = 0, rafId = 0, shownPlant = null;

  function paintStage() {
    const dpr = win.devicePixelRatio || 1;
    const availW = wrap.clientWidth || 336;
    const availH = Math.min(0.6 * win.innerHeight, 640);
    const n = fitScale(availW, availH, dpr);
    stage.width = SCENE_W * n; stage.height = SCENE_H * n;
    stage.style.width = (stage.width / dpr) + "px";
    stage.style.height = (stage.height / dpr) + "px";
    const rgba = composeScene(render(toy.view(), phase));
    offCtx.putImageData(new win.ImageData(rgba, SCENE_W, SCENE_H), 0, 0);
    const ctx = stage.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(off, 0, 0, stage.width, stage.height);
  }

  function paintTitle() {
    const dpr = win.devicePixelRatio || 1;
    const m = textMask("Commit garden");
    const availW = wrap.clientWidth || 336;
    const target = Math.min(availW * 0.8, 360);
    const n = Math.max(1, Math.floor((target * dpr) / m.w));
    title.width = m.w * n; title.height = m.h * n;
    title.style.width = (title.width / dpr) + "px";
    title.style.height = (title.height / dpr) + "px";
    const ctx = title.getContext("2d");
    ctx.fillStyle = "rgb(" + TITLE_INK.join(",") + ")";
    for (let y = 0; y < m.h; y++) {
      for (let x = 0; x < m.w; x++) {
        if (m.bits[y * m.w + x]) ctx.fillRect(x * n, y * n, n, n);
      }
    }
  }

  function showStatus(s) {
    $("status").textContent = s.line;
    $("detail").textContent = s.detail;
    stage.setAttribute("aria-label", s.line);
    stage.title = s.tooltip;
    const current = toy.garden().plant || "sprout";
    if (current !== shownPlant) { $("plant").value = current; shownPlant = current; }
    $("plant-it").disabled = $("plant").value === current;
    $("saved-note").textContent = toy.persisted()
      ? "Your garden is saved in this browser only."
      : "This browser does not let the page save; the garden resets on reload.";
    paintStage();
  }

  function sway() {
    win.cancelAnimationFrame(rafId);
    const reduced = win.matchMedia && win.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;
    const t0 = win.performance.now();
    const step = (now) => {
      const p = (now - t0) / SWAY_MS;
      if (p >= 1) { phase = 0; paintStage(); return; }
      phase = p; paintStage();
      rafId = win.requestAnimationFrame(step);
    };
    rafId = win.requestAnimationFrame(step);
  }

  const dialog = $("confirm");
  function confirmDialog(text, okLabel) {
    return new Promise((resolve) => {
      $("confirm-text").textContent = text;
      $("confirm-ok").textContent = okLabel;
      const done = () => { dialog.removeEventListener("close", done); resolve(dialog.returnValue === "ok"); };
      dialog.returnValue = "cancel";
      dialog.addEventListener("close", done);
      dialog.showModal();
    });
  }

  $("commit-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = $("msg");
    const r = toy.commit(input.value);
    input.value = "";
    input.focus();
    showStatus(r);
    if (r.counted) sway();
  });
  $("day").addEventListener("click", () => { toy.refresh(); showStatus(toy.dayPasses()); });
  $("replant").addEventListener("click", async () => {
    toy.refresh();
    if (await confirmDialog("Replant? Your commit count starts again at 0.", "Replant")) {
      showStatus(toy.replant());
    } else showStatus(toy.status());
  });
  $("plant").addEventListener("change", () => {
    $("plant-it").disabled = $("plant").value === (toy.garden().plant || "sprout");
  });
  $("plant-it").addEventListener("click", async () => {
    const name = $("plant").value;
    toy.refresh();
    if (await confirmDialog("Changing the plant resets your commit count.", "Change plant")) {
      showStatus(toy.changePlant(name));
    } else {
      $("plant").value = toy.garden().plant || "sprout";
      showStatus(toy.status());
    }
    $("plant").focus(); // "Plant it" is disabled now and cannot keep the focus
  });
  doc.addEventListener("visibilitychange", () => {
    if (doc.visibilityState === "visible") showStatus(toy.refresh());
  });

  const redraw = () => { paintTitle(); paintStage(); };
  if (win.ResizeObserver) new win.ResizeObserver(redraw).observe(wrap);
  win.addEventListener("resize", redraw);
  let mq = null;
  const watchDpr = () => {
    if (!win.matchMedia) return;
    if (mq) mq.removeEventListener("change", onDpr);
    mq = win.matchMedia("(resolution: " + (win.devicePixelRatio || 1) + "dppx)");
    mq.addEventListener("change", onDpr);
  };
  function onDpr() { redraw(); watchDpr(); }
  watchDpr();

  paintTitle();
  showStatus(toy.refresh());
}

if (typeof document !== "undefined") start(document, window);
