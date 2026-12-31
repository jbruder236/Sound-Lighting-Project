// Presentation only. The six measured values, control channel and LED path
// never depend on the display clock.
const BANDS = 6;
const HISTORY = 4000;
const STALE = 750;
const ATTACK = 32;
const RELEASE = 142;
const HOLD = 190;
const cells = () => new Float32Array(BANDS);

export class BandMotion {
  constructor() {
    this.target = cells();
    this.front = cells();
    this.peak = cells();
    this.hold = new Float64Array(BANDS);
    this.history = [];
    this.updated = this.sampled = null;
  }

  sample(now, values) {
    if (values.length !== BANDS) {
      this.updated = this.sampled = null;
      this.history.length = 0;
      this.front.fill(0);
      this.target.fill(0);
      this.peak.fill(0);
      this.hold.fill(0);
      return;
    }
    const start = this.sampled === null || now - this.sampled > STALE;
    if (!start) this.advance(now);
    this.sampled = now;
    for (let i = 0; i < BANDS; i++) {
      const raw = Number.isFinite(values[i]) ? Math.min(1, Math.max(0, values[i])) : 0;
      this.target[i] = Math.sqrt(raw);
    }
    if (start) {
      this.history.length = 0;
      this.updated = now;
      this.front.set(this.target);
      this.peak.set(this.target);
      this.hold.fill(now + HOLD);
      this.advance(now);
    }
  }

  advance(now) {
    if (this.updated === null) return;
    const dt = Math.max(0, now - this.updated);
    const up = 1 - Math.exp(-dt / ATTACK),
      down = 1 - Math.exp(-dt / RELEASE);
    for (let i = 0; i < BANDS; i++) {
      const delta = this.target[i] - this.front[i];
      this.front[i] += delta * (delta > 0 ? up : down);
      const fall = Math.max(0, now - Math.max(this.updated, this.hold[i])) * 0.00115;
      if (this.front[i] >= this.peak[i]) this.hold[i] = now + HOLD;
      this.peak[i] = Math.max(this.front[i], this.peak[i] - fall);
    }
    this.updated = now;
    // Bound history independently of the monitor refresh rate.
    const h = this.history;
    if (!h.length || now - h.at(-1).time >= 30) {
      h.push({ time: now, levels: this.front.slice() });
      while (h[0].time < now - HISTORY - 300) h.shift();
    }
  }

  // Use a wider time footprint only on *older* contours, away from the live
  // edge. This makes the depth of the plot flow even on a bursty connection.
  contour(now, depth, out) {
    const time = now - HISTORY * depth;
    const width = 83 + 281 * Math.sqrt(depth);
    out.fill(0);
    let weight = 0;
    for (let j = this.history.length - 1; j >= 0; j--) {
      const sample = this.history[j];
      const t = (time - sample.time) / width;
      if (t > 1) break;
      if (t < -1) continue;
      const k = (1 - t * t) ** 2;
      weight += k;
      for (let b = 0; b < BANDS; b++) out[b] += k * sample.levels[b];
    }
    if (!weight) return false;
    for (let b = 0; b < BANDS; b++) out[b] /= weight;
    return true;
  }
}

// Uniform cubic splines join the measured band centers with continuous
// curvature. Endpoints taper to the floor, without overshoot below it.
function trace(w, h, depth, levels) {
  const s = 1 / (1 + depth * 0.43);
  const bottom = h * (0.952 - depth * 0.69 * s);
  const x = (i) => w * (0.5 + (Math.min(1, Math.max(0, (i + 0.5) / BANDS)) - 0.5) * s);
  const y = (i) => bottom - h * 0.63 * s * (levels[i] || 0);
  const p = new Path2D();
  p.moveTo(x(-1), bottom);
  for (let i = -2; i < BANDS + 1; i++) {
    p.bezierCurveTo(
      (2 * x(i) + x(i + 1)) / 3,
      (2 * y(i) + y(i + 1)) / 3,
      (x(i) + 2 * x(i + 1)) / 3,
      (y(i) + 2 * y(i + 1)) / 3,
      (x(i) + 4 * x(i + 1) + x(i + 2)) / 6,
      (y(i) + 4 * y(i + 1) + y(i + 2)) / 6,
    );
  }
  return p;
}

function gradients({ ctx, w }, colors) {
  const ramp = ctx.createLinearGradient(0, 0, w, 0);
  const fill = ctx.createLinearGradient(0, 0, w, 0);
  const front = ctx.createLinearGradient(0, 0, w, 0);
  colors.forEach((color, i) => {
    const x = (i + 0.5) / BANDS;
    // Tint the dark base once per stop. Drawing both layers separately
    // used to fill the same overlapping area twice for every contour.
    const rgb = parseInt(color.slice(1), 16);
    const tint = (t) =>
      "rgb(" +
      [14, 23, 38]
        .map((c, channel) => Math.round(c * (1 - t) + ((rgb >> (16 - 8 * channel)) & 255) * t))
        .join(",") +
      ")";
    ramp.addColorStop(x, color);
    fill.addColorStop(x, tint(0.095));
    front.addColorStop(x, tint(0.156));
  });
  return { width: w, colors, ramp, fill, front };
}

function contours({ ctx, w, h }, motion, now, still, { ramp, fill, front }) {
  ctx.beginPath();
  for (let i = 0; i <= 24; i++) {
    const t = i / 24;
    const scale = 1 / (1 + t * 0.43);
    const y = h * (0.952 - t * 0.69 * scale);
    ctx.moveTo(w * (0.5 + (t - 0.5) / 1.43), h * (0.952 - 0.69 / 1.43));
    ctx.lineTo(w * t, h * 0.952);
    ctx.moveTo(w * (0.5 - 0.5 * scale), y);
    ctx.lineTo(w * (0.5 + 0.5 * scale), y);
  }
  ctx.lineWidth = 0.7;
  ctx.strokeStyle = "#83b5d51c";
  ctx.stroke();
  if (motion.sampled === null) return;

  const row = cells();
  const count = Math.max(22, Math.min(38, Math.round(h / 6)));
  const elapsed = now - motion.history[0].time;
  for (let j = still ? 0 : count; j >= 0; j--) {
    // Closely spaced lines near the crest join quick attacks to the trail.
    const d = (j / count) ** 1.25;
    if (j && !motion.contour(now, d, row)) continue;
    const p = trace(w, h, d, j ? row : still ? motion.target : motion.front);
    const a = j ? Math.min(1, Math.max(0, (elapsed - d * HISTORY + 90) / 200)) : 1;
    // Canvas fills an open outline down to its baseline, leaving the
    // brighter crest free of the wireframe diagonals of the old plot.
    ctx.globalAlpha = (j ? 0.63 - 0.217 * d : 0.949) * a;
    ctx.fillStyle = j ? fill : front;
    ctx.fill(p);
    ctx.globalAlpha = j ? (0.1 + 0.7 * (1 - d) ** 1.4) * a : 1;
    ctx.strokeStyle = ramp;
    ctx.lineWidth = j ? 0.9 : 2.1;
    if (!j) {
      ctx.shadowColor = "#9ee5ff9c";
      ctx.shadowBlur = 7;
    }
    ctx.stroke(p);
  }
}

function stereo({ ctx, w, h }, motion, still) {
  const height = h * 0.86,
    pitch = w / BANDS;
  const count = Math.max(12, Math.min(26, Math.round(height / 8)));
  const dy = height / count,
    cellWidth = pitch * 0.78;
  const bottom = h * 0.94;
  const meter = motion.sampled !== null;
  const track = ctx.createLinearGradient(0, h, 0, 0);
  for (const [k, color] of [
    [0, "#43ccb7"],
    [0.45, "#91ffea"],
    [0.67, "#dbfff8"],
    [0.685, "#ffcf88"],
    [0.84, "#ff9843"],
    [1, "#ff5041"],
  ])
    track.addColorStop(k, color);
  ctx.fillStyle = "#080f18";
  ctx.beginPath();
  ctx.roundRect(0, h * 0.02, w, h * 0.97, 10);
  ctx.fill();
  const lit = new Path2D(),
    unlit = new Path2D(),
    tips = new Path2D();
  for (let i = 0; i < BANDS; i++) {
    const x = (i + 0.5) * pitch - cellWidth / 2;
    const v = meter ? (still ? motion.target : motion.front)[i] * count : 0;
    const top = motion.peak[i] < 0.003 ? 0 : Math.min(count, Math.ceil(motion.peak[i] * count));
    for (let r = 0; r < count; r++) {
      const y = bottom - (r + 1) * dy;
      const sy = Math.max(1, dy - 1.8);
      unlit.rect(x, y, cellWidth, sy);
      const f = Math.min(1, Math.max(0, v - r));
      if (f > 0) lit.rect(x, y + sy * (1 - f), cellWidth, sy * f);
      if (r === top - 1 && meter && !still) tips.rect(x, y, cellWidth, sy * 0.6);
    }
  }
  ctx.fillStyle = "#192a32";
  ctx.fill(unlit);
  ctx.shadowColor = "#66ffe488";
  ctx.shadowBlur = 9;
  ctx.fillStyle = track;
  ctx.fill(lit);
  ctx.shadowColor = "#ff8b3dcc";
  ctx.shadowBlur = 6;
  ctx.fillStyle = "#ffb661";
  ctx.fill(tips);
  ctx.shadowBlur = 0;
  ctx.fillStyle = "#0b182344";
  for (let i = 0; i < BANDS; i++) {
    const base = (i + 0.5) * pitch - cellWidth / 2;
    for (let j = 1; j < 5; j++) ctx.fillRect(base + (j * cellWidth) / 5, bottom - height, 1, height);
  }
}

export function spectrumDisplay(canvas, getContext, visible, colors, reduce) {
  const motion = new BandMotion();
  const label = document.getElementById("surface-state");
  const controls = [...document.querySelectorAll("[data-display]")];
  let palette;
  let style = "surface",
    request = 0,
    lastPaint = -Infinity;
  try {
    if (localStorage.getItem("studio.spectrum") === "stereo") style = "stereo";
  } catch {
    /* Volatile in a private context */
  }

  function paint(timestamp) {
    request = 0;
    if (!visible() || document.hidden || document.fullscreenElement) return;
    const now = performance.now();
    const still = reduce.matches;
    if (timestamp - lastPaint >= 1000 / 65 || still || motion.sampled === null) {
      const c = getContext(canvas);
      if (!c) return;
      lastPaint = timestamp;
      motion.advance(now);
      const text =
        motion.sampled === null
          ? "No signal"
          : still
            ? "Current levels"
            : style === "surface"
              ? "4 s history"
              : "Peak hold";
      if (label.textContent !== text) label.textContent = text;
      c.ctx.clearRect(0, 0, c.w, c.h);
      c.ctx.save();
      if (style === "stereo") stereo(c, motion, still);
      else {
        const bands = colors();
        if (palette?.width !== c.w || palette.colors !== bands) palette = gradients(c, bands);
        contours(c, motion, now, still, palette);
      }
      c.ctx.restore();
    }
    if (!still && motion.sampled !== null && now - motion.sampled < STALE) redraw();
  }

  function redraw() {
    if (!request) request = requestAnimationFrame(paint);
  }

  function select(id) {
    style = id;
    for (const el of controls) el.setAttribute("aria-pressed", String(el.dataset.display === style));
    canvas.setAttribute(
      "aria-label",
      style === "surface"
        ? "Four seconds of frequency levels. Bass at left, highs at right, newest readings in front."
        : "Six segmented frequency meters with amber peak markers, bass to highs.",
    );
    lastPaint = -Infinity;
    redraw();
  }
  for (const el of controls)
    el.addEventListener("click", () => {
      select(el.dataset.display);
      try {
        localStorage.setItem("studio.spectrum", style);
      } catch {
        /* optional */
      }
    });
  select(style);
  document.addEventListener("fullscreenchange", redraw);
  document.addEventListener("visibilitychange", redraw);
  reduce.addEventListener("change", redraw);
  new ResizeObserver(redraw).observe(canvas);
  return (values) => {
    motion.sample(performance.now(), values);
    if (visible()) redraw();
  };
}
