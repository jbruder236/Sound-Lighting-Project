const $ = (id) => document.getElementById(id);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const escapeHTML = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const clamp = (x, low, high) => Math.max(low, Math.min(high, x));
const validColor = (s) => typeof s === "string" && /^#[\da-f]{6}$/i.test(s);
const numeric = (x, digits = 1) =>
  Number.isFinite(x) ? x.toFixed(digits) : "—";
const icons = {
  orbit: '<ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(-30 12 12)"/><circle cx="12" cy="12" r="8"/><circle cx="20" cy="7" r="2" fill="currentColor"/>',
  reset: '<path d="M3 11a9 9 0 1 1 3 8M3 4v7h7"/>',
  collapse: '<path d="M9 3v6H3m12-6v6h6M3 15h6v6m12-6h-6v6"/>',
  expand: '<path d="M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6"/>',
  studio:
    '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  palette:
    '<circle cx="12" cy="12" r="9"/><path d="M12 3c-6 6 6 12 0 18M3 12h18"/>',
  signal: '<path d="M3 13h3l3-8 5 15 4-10 3 3"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  wave: '<path d="M3 10v4m4-8v12m5-16v20m5-16v12m4-8v4"/>',
  power: '<path d="M12 2v10m-6-7a9 9 0 1 0 12 0"/>',
};
for (const el of $$("[data-icon]"))
  el.innerHTML = `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${icons[el.dataset.icon] || ""}</svg>`;

const palettes = [
  {
    id: "aurora",
    name: "Aurora",
    subtitle: "A northern state of mind",
    note: "Cyan, blue, and violet in slow-moving curtains.",
    tag: "COOL / ETHEREAL",
  },
  {
    id: "sunset",
    name: "Sunset",
    subtitle: "Stay in the golden hour",
    note: "Warm pinks and golden light that take their time.",
    tag: "WARM / UNWIND",
  },
  {
    id: "ocean",
    name: "Ocean",
    subtitle: "A deeper kind of calm",
    note: "Deep blue and turquoise, drifting with the tide.",
    tag: "DEEP / TRANQUIL",
  },
  {
    id: "ember",
    name: "Ember",
    subtitle: "Keep the warmth going",
    note: "Slow-burning amber with a little fire in it.",
    tag: "WARM / INTIMATE",
  },
  {
    id: "candy",
    name: "Candy",
    subtitle: "A sweeter side of color",
    note: "Soft violet and saturated pink, playfully blended.",
    tag: "BRIGHT / PLAYFUL",
  },
  {
    id: "rainbow",
    name: "Rainbow",
    subtitle: "The whole color spectrum",
    note: "Rich, saturated color flowing through the room.",
    tag: "FULL / VIBRANT",
  },
  {
    id: "workshop",
    name: "White",
    subtitle: "A little clarity",
    note: "Steady white light, from warm amber to cool daylight.",
    tag: "STEADY / FOCUSED",
  },
  {
    id: "custom",
    name: "Your color",
    subtitle: "Find your signature shade",
    note: "Your favorite hue, carried through a slow-moving glow.",
    tag: "PERSONAL / LIMITLESS",
  },
];
const effects = [
  {
    id: "flow",
    name: "Flow",
    label: "Smooth color",
    description:
      "Bass, mids and highs blend into slow sweeps of color.",
    art: '<path d="M0 35Q25 0 50 25T100 25T150 15M0 42Q25 7 50 32T100 32T150 22M0 49Q25 14 50 39T100 39T150 29"/>',
  },
  {
    id: "warble",
    name: "Warble",
    label: "Outward ripples",
    description:
      "Waves of color travel from the center to both ends.",
    art: '<path d="M0 30h18Q30 30 36 10Q42 0 48 30T72 30T96 30T120 30h30M0 40h18Q30 40 36 20Q42 10 48 40T72 40T96 40T120 40h30"/>',
  },
  {
    id: "punch",
    name: "Punch",
    label: "Beat accents",
    description:
      "Beats trigger quick bursts of contrasting color.",
    art: '<path d="M0 35h22l7-20 9 30 12-40 12 40 8-20 9 10h25l9-15 8 25 9-10h20"/>',
  },
  {
    id: "sections",
    name: "Sections",
    label: "Color in motion",
    description:
      "Each sample moves the previous colors along the strip.",
    art: '<path d="M0 35h18V15h20v20h20V8h20v27h20V20h20v15h32M0 43h150"/>',
  },
];
const bandNames = ["Bass", "Body", "Mids", "Lead", "Air", "Shine"];
const bandRanges = [
  "40–160 Hz",
  "160–400 Hz",
  "400–1k Hz",
  "1–2.5k Hz",
  "2.5–6k Hz",
  "6–12k Hz",
];
const bandColors = [
  "#f6a05b",
  "#ef785d",
  "#e778aa",
  "#b48dde",
  "#739edb",
  "#71d3c6",
];
const punchColors = [
  "#f27e72",
  "#eeb75b",
  "#9bcb72",
  "#69d6cf",
  "#7e96ee",
  "#d283dc",
];

function paletteCard(p) {
  return `<button class="palette-card" data-palette="${p.id}" data-control aria-pressed="false" aria-label="${p.name} palette"><div class="palette-art art-${p.id}"><span class="palette-art-label">${p.tag}</span><span class="palette-check" aria-hidden="true">✓</span></div><div class="palette-meta"><span><strong>${p.name}</strong><small>${p.subtitle}</small></span><span aria-hidden="true">↗</span></div></button>`;
}
$("studio-palettes").innerHTML = palettes.map(paletteCard).join("");
$("library-palettes").innerHTML = palettes.map(paletteCard).join("");
// Render each palette once. A folded ribbon of fine contours picks up the
// palette colors, with depth shading from the changing slope of the folds.
const pigments = [
  ["#50ffe5", "#3a82ff", "#bd82ff"],
  ["#ff397a", "#ff794a", "#ffe793"],
  ["#174fea", "#39c6ff", "#3bffd3"],
  ["#cd164a", "#ff591f", "#ffba59"],
  ["#8565ff", "#f066ff", "#ff88a1"],
  ["#ff5c75", "#ffb149", "#6ff26d", "#2ccde2", "#af7af6"],
  ["#ffa551", "#fff5d0", "#bbe4ff"],
  ["#57eeff", "#b99dff", "#ff75a3", "#ffcb64"],
];
function paintPalettes() {
  palettes.forEach(({ id }, i) => {
    const art = document.createElement("canvas");
    art.width = 480;
    art.height = 440;
    const ctx = art.getContext("2d");
    const tint = ctx.createLinearGradient(-184, -80, 184, 80);
    pigments[i].forEach((color, j, list) => tint.addColorStop(j / (list.length - 1), color));
    ctx.fillStyle = "#090d19";
    ctx.fillRect(0, 0, 480, 440);
    ctx.fillStyle = pigments[i][1];
    ctx.globalAlpha = 0.16;
    ctx.fillRect(0, 0, 480, 440);
    ctx.lineWidth = 1.4;
    ctx.save();
    ctx.translate(240, 220);
    ctx.rotate([-.62, .26, -.22, -.97, .67, -.46, .25, .95][i]);
    for (let line = 0; line <= 115; line++) {
      const z = line / 115;
      const y = (z - .5) * 460;
      const phase = i * 1.3 + z * 4.2;
      ctx.beginPath();
      ctx.moveTo(-390, 420);
      for (let x = -390; x <= 390; x += 5) {
        const u = x / 190;
        const ridge = 93 * Math.sin(u * 1.8 + phase)
          + 43 * Math.cos(u * (i % 3 + 1) - phase * 1.1);
        ctx.lineTo(x, y + ridge);
      }
      ctx.lineTo(390, 420);
      ctx.fillStyle = "#090d19";
      ctx.globalAlpha = .8;
      ctx.fill();
      ctx.fillStyle = tint;
      ctx.globalAlpha = .08 + .74 * Math.pow(Math.sin(7 * z + i), 4);
      ctx.fill();
      ctx.strokeStyle = tint;
      ctx.globalAlpha = .5;
      ctx.stroke();
    }
    ctx.restore();
    for (const tile of $$(".art-" + id)) {
      const copy = art.cloneNode();
      copy.setAttribute("aria-hidden", "true");
      copy.getContext("2d").drawImage(art, 0, 0);
      tile.prepend(copy);
    }
  });
}
paintPalettes();
$("effect-grid").innerHTML = effects
  .map(
    (e) =>
      `<button class="effect-card" data-effect="${e.id}" data-control aria-pressed="false"><div class="effect-art"><svg viewBox="0 0 150 55" aria-hidden="true">${e.art}</svg></div><strong>${e.name}</strong><small>${e.label}</small></button>`,
  )
  .join("");
for (const [id, className] of [
  ["studio-bands", "band-meter"],
  ["signal-bands", "spectrum-band"],
]) {
  $(id).innerHTML = bandNames
    .map(
      (name, i) =>
        `<div class="${className}" style="--band-color:${bandColors[i]}">${className === "spectrum-band" ? "<output>—</output>" : ""}<div class="meter-track"><div class="meter-fill"></div></div><span>${name}</span>${className === "band-meter" ? "<output>—</output>" : `<small>${bandRanges[i]}</small>`}</div>`,
    )
    .join("");
}

let state = null,
  connected = false,
  socket = null,
  reconnectTimer = null,
  lastMessage = 0;
let pending = {},
  inFlight = {},
  writeBusy = false,
  writeTimer = null,
  pendingMessage = "",
  saveError = "";
let combosSignature = "",
  lastInspector = "",
  currentView = "studio",
  paintQueued = false;
let toastTimer = null,
  history = [],
  lastHistory = 0,
  draft = null;
const editing = new Set();

function showToast(message, error = false) {
  clearTimeout(toastTimer);
  $("toast").textContent = message;
  $("toast").classList.toggle("error", error);
  $("toast").hidden = false;
  toastTimer = setTimeout(
    () => {
      $("toast").hidden = true;
    },
    error ? 7500 : 3000,
  );
}
function canControl() {
  return connected && state?.controls;
}
function setView() {
  const id = location.hash.slice(1);
  currentView = ["studio", "library", "signal"].includes(id) ? id : "studio";
  for (const el of $$(".view")) el.hidden = el.id !== `view-${currentView}`;
  for (const el of $$(".nav-link")) {
    el.classList.toggle("active", el.dataset.view === currentView);
    if (el.dataset.view === currentView)
      el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  }
  document.title = `Sound Lighting · ${{ studio: "Studio", library: "Color library", signal: "Signal & health" }[currentView]}`;
  render();
  requestPaint();
}
window.addEventListener("hashchange", () => {
  setView();
  window.scrollTo({ top: 0 });
});

function accept(snapshot) {
  if (state && state.instance === snapshot.instance && snapshot.seq < state.seq)
    return;
  if (state && state.instance !== snapshot.instance) {
    pending = {};
    inFlight = {};
    history = [];
    showToast("Studio reconnected. Live settings refreshed.");
  }
  state = snapshot;
  if (!state.controls) {
    pending = {};
    editing.clear();
  }
  render();
}
function connect() {
  clearTimeout(reconnectTimer);
  socket = new WebSocket(
    `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/api/live`,
  );
  socket.addEventListener("message", (event) => {
    try {
      const data = JSON.parse(event.data);
      if (!data.instance || !Number.isInteger(data.seq)) return;
      connected = true;
      lastMessage = performance.now();
      accept(data);
    } catch {
      socket.close();
    }
  });
  socket.addEventListener("close", () => {
    connected = false;
    pending = {};
    editing.clear();
    history = [];
    render();
    reconnectTimer = setTimeout(connect, 1800);
  });
  socket.addEventListener("error", () => socket.close());
}
// A wedged server is different from a healthy socket; do not leave controls live.
setInterval(() => {
  if (connected && performance.now() - lastMessage > 6500) {
    connected = false;
    pending = {};
    editing.clear();
    socket.close();
    render();
  }
}, 1000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    if (lastMessage && performance.now() - lastMessage > 6500) {
      connected = false;
      pending = {};
      socket?.close();
    }
    render();
  }
});

function queueChanges(changes, message = "") {
  if (!canControl()) {
    showToast("The studio is disconnected. Nothing was queued.", true);
    return;
  }
  Object.assign(pending, changes);
  pendingMessage = message;
  saveError = "";
  // Throttle drags instead of waiting for an 85 ms pause between events.
  if (!writeTimer && !writeBusy) writeTimer = setTimeout(flushChanges, 32);
  renderSaveState();
}
async function flushChanges() {
  writeTimer = null;
  if (writeBusy || !Object.keys(pending).length) return;
  const changes = pending,
    message = pendingMessage;
  pending = {};
  pendingMessage = "";
  try {
    await writeChanges(changes, null, message);
  } catch (error) {
    pending = {};
    showToast(error.message, true);
  }
}
async function writeChanges(changes, expected = null, message = "") {
  if (!canControl())
    throw new Error("Controls unavailable. Nothing was queued.");
  if (writeBusy)
    throw new Error("A change is still saving. Try again in a moment.");
  expected ??= Object.fromEntries(
    Object.keys(changes).map((key) => [
      key,
      structuredClone(state.settings[key]),
    ]),
  );
  writeBusy = true;
  inFlight = changes;
  saveError = "";
  renderControls();
  renderSaveState();
  try {
    const response = await fetch("/api/settings", {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        "X-Lighting-Client": "studio",
      },
      body: JSON.stringify({ changes, expected }),
      signal: AbortSignal.timeout(8000),
    });
    const data = await response.json();
    if (!response.ok) {
      if (data.state) accept(data.state);
      throw new Error(
        data.error || "Change could not be saved. Check the live settings.",
      );
    }
    accept(data);
    if (message) showToast(message);
  } catch (error) {
    saveError =
      error.name === "TimeoutError" || error instanceof TypeError
        ? "Save not confirmed. Check live settings before retrying."
        : error.message;
    pending = {};
    throw new Error(saveError);
  } finally {
    writeBusy = false;
    inFlight = {};
    if (Object.keys(pending).length && !writeTimer)
      writeTimer = setTimeout(flushChanges, 0);
    render();
  }
}
function renderControls() {
  for (const el of $$("[data-control], [data-setting]"))
    el.disabled = !canControl() || (writeBusy && el.type !== "range");
  if (state?.settings?.combos.length >= 32) $("new-combo").disabled = true;
}
function renderSaveState() {
  const busy = writeBusy || Object.keys(pending).length;
  $("save-state").textContent = !connected
    ? "Waiting for studio"
    : !state?.controls
      ? state?.readonly
        ? "Read only"
        : "Controls paused"
      : saveError
        ? "Save unconfirmed"
        : busy
          ? "Saving changes…"
          : state.demo
            ? "Demo saved"
            : "Saved to your Pi";
  $("save-dot").className =
    `status-dot ${canControl() && !saveError ? "online" : "offline"}`;
}
function layout() {
  const n = state?.status?.blocks_per_strip;
  const known = Number.isInteger(n) && n >= 1 && n <= 2000;
  return { blocks: known ? n : 100, known };
}
function liveColors() {
  const data = state?.status;
  if (!connected || !data || data.stale || !layout().known) return [];
  const colors = data.strip_preview;
  const n = layout().blocks;
  if (
    !Array.isArray(colors) ||
    colors.length < n ||
    !colors.slice(0, n).every(validColor)
  )
    return [];
  return colors.slice(0, n);
}
function boosted(color) {
  if (!validColor(color)) return "#30382a";
  const rgb = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  const peak = Math.max(...rgb);
  return peak
    ? "#" +
        rgb
          .map((c) =>
            Math.round((c / peak) * 255)
              .toString(16)
              .padStart(2, "0"),
          )
          .join("")
    : "#000000";
}
function updateRange(id, value, suffix = "") {
  const el = $(id);
  if (
    !editing.has(id) &&
    !(el.dataset.setting in pending) &&
    !(el.dataset.setting in inFlight)
  )
    el.value = value;
  el.style.setProperty(
    "--fill",
    `${((Number(el.value) - Number(el.min)) / (Number(el.max) - Number(el.min))) * 100}%`,
  );
  $(id + "-value").textContent =
    id === "sequence_speed" ? speedLabel(el.value) : el.value + suffix;
  el.setAttribute(
    "aria-valuetext",
    id === "sequence_speed"
      ? speedLabel(el.value)
      : `${el.value}${id === "brightness" ? " percent" : suffix}`,
  );
}
function speedLabel(value) {
  return Number(value) === 0 ? "Still" : `${Number(value)} groups/s`;
}
function render() {
  const s = state?.settings,
    d = state?.status || {};
  const live = connected && !d.stale;
  const piConnected = connected && !!(d.control_connected ?? !d.stale);

  $("viewers").textContent =
    `${state?.clients || 1} ${state?.clients === 1 ? "view" : "views"} in sync`;
  $("connection-pill").innerHTML =
    `<i class="status-dot ${piConnected ? "online" : "offline"}"></i><span>${!connected ? "Reconnecting" : state?.demo ? "Demo studio" : piConnected ? "Pi connected" : "Pi offline"}</span>`;
  $("device-dot").className = `status-dot ${live ? "online" : "offline"}`;
  $("device-status").textContent = !connected
    ? "Studio disconnected"
    : state?.demo
      ? "Simulated installation"
      : live
        ? "Engine running"
        : piConnected
          ? "Engine unavailable"
          : "Reconnecting to Pi";
  $("hardware-label").textContent =
    `Strip · ${layout().blocks} LED groups${layout().known ? "" : " (assumed)"}`;
  let notice = !connected
    ? "Connecting to your studio. Controls resume when live state returns; no changes are queued."
    : state?.error
      ? state.error
      : !piConnected
        ? `${state?.connection || "Pi unavailable"}. Controls will return automatically. Unsent changes are discarded.`
        : state?.readonly
          ? "Read-only studio. You can explore the live output; changing settings is disabled."
          : state?.demo
            ? "Demo studio · Light and audio are simulated. Try every control—your physical lights stay untouched."
            : !live
              ? "The Pi is connected, but the light engine is not reporting fresh output. Saved settings can still be changed."
              : "";
  if (d.settings_error) notice = `Settings need attention: ${d.settings_error}`;
  $("connection-banner").hidden = !notice;
  $("connection-banner").textContent = notice;
  renderControls();
  renderSaveState();
  if (s) {
    const sound = s.behavior === "sound";
    const palette = palettes.find((p) => p.id === s.scene);
    const effect =
      effects.find((e) => e.id === s.frequency_style) || effects[0];
    $("room-kicker").textContent = sound
      ? "SOUND-REACTIVE LIGHT"
      : s.scene === "sequence"
        ? "YOUR COLOR COMBO"
        : "AMBIENT PALETTE";
    $("room-name").textContent = sound
      ? effect.name
      : s.scene === "sequence"
        ? s.combo
        : palette?.name || "Your atmosphere";
    updateRange("brightness", Math.round((s.brightness / 255) * 100));
    updateRange("white", s.white);
    updateRange("punch", s.punch);
    updateRange("sections_hz", s.sections_hz, " Hz");
    updateRange("sequence_speed", s.sequence_speed ?? 0);
    $("brightness-caption").textContent =
      s.brightness === 0 ? "Lights off" : "Brightness";
    for (const el of $$("[data-brightness]"))
      el.classList.toggle(
        "selected",
        Number(el.dataset.brightness) ===
          Math.round((s.brightness / 255) * 100),
      );
    for (const el of $$("[data-mode]"))
      el.setAttribute("aria-pressed", String(el.dataset.mode === s.behavior));
    for (const el of $$("[data-palette]"))
      el.setAttribute(
        "aria-pressed",
        String(!sound && el.dataset.palette === s.scene),
      );
    for (const el of $$("[data-effect]"))
      el.setAttribute(
        "aria-pressed",
        String(el.dataset.effect === s.frequency_style),
      );
    $("ambient-controls").hidden = sound;
    $("sound-controls").hidden = !sound;
    $("custom-controls").hidden = s.scene !== "custom";
    $("white-controls").hidden = s.scene !== "workshop";
    $("selected-combo").hidden = s.scene !== "sequence";
    $("selected-combo-name").textContent = s.combo;
    if (!editing.has("custom")) {
      $("custom-picker").value = s.color;
      $("custom-hex").value = s.color;
    }
    $("punch-control").hidden = effect.id !== "punch";
    $("sections-control").hidden = effect.id !== "sections";
    $("effect-detail-description").textContent = effect.description;
    renderCombos();
  }
  const colors = liveColors();
  $("preview-badge").innerHTML =
    `<i class="status-dot ${colors.length ? "online" : "offline"}"></i>${state?.demo ? "SIMULATED" : colors.length ? "LIVE OUTPUT" : "UNAVAILABLE"}`;
  $("render-rate").textContent = `${live ? numeric(d.render_hz, 0) : "—"} FPS`;
  $("strip-count").textContent = `${layout().blocks} LED groups`;
  $("preview-note").textContent = !colors.length
    ? "Live output unavailable. Waiting for fresh LED commands."
    : state?.demo
      ? "Simulation · Approximate layout · Colors boosted for visibility."
      : "Live commands · Approximate layout · Colors boosted for visibility.";
  renderMiniStrip(colors);
  const tint = $("view-studio").style;
  for (const [key, pos] of [["--west", 0.18], ["--east", 0.82]]) {
    const index = Math.floor((windowFirst ? pos : 1 - pos) * colors.length);
    const color = colors[index];
    tint.setProperty(key, color && color !== "#000000" ? boosted(color) : "#6498bd");
  }
  if ($("strip-dialog").open) renderInspector(colors);
  renderSignal(live, d);
  requestPaint();
}
function renderMiniStrip(colors) {
  const n = Math.min(layout().blocks, 200); // Compact overview; inspector retains every group.
  const strip = $("mini-strip");
  if (strip.children.length !== n)
    strip.replaceChildren(
      ...Array.from({ length: n }, () => document.createElement("span")),
    );
  [...strip.children].forEach((el, i) => {
    el.style.background = colors.length
      ? boosted(colors[Math.floor((i * colors.length) / n)])
      : "#30382a";
  });
}
function renderCombos() {
  const s = state.settings;
  const signature = JSON.stringify([
    s.combos,
    s.combo,
    s.scene,
    s.behavior,
    state.combo_presets,
  ]);
  if (signature === combosSignature) return;
  combosSignature = signature;
  $("quick-patterns").hidden = !s.combos.length;
  $("pattern-list").innerHTML = s.combos.slice(0, 4).map((combo, i) => {
    const active = s.scene === "sequence" && s.combo === combo.name;
    const stripes = patternColors(combo, 32).map((color) =>
      `<i style="background:${boosted(color)}"></i>`).join("");
    return `<button data-apply-combo="${i}" data-control aria-pressed="${active}">
      <span class="swatch">${stripes}</span><span>${escapeHTML(combo.name)}</span></button>`;
  }).join("");
  const presetCards = (state.combo_presets || [])
    .map((preset) => {
      const colors = patternColors(preset.combo, 40);
      return `<article class="combo-card preset-card"><div class="combo-preview" aria-hidden="true">${colors.map((c) => `<span style="background:${boosted(c)}"></span>`).join("")}</div><div class="combo-info"><span class="eyebrow">PRESET / MARCHING COLOR</span><h3>${escapeHTML(preset.combo.name)}</h3><p>Purple · mint · pink. One group each, on the move.</p><div class="combo-actions"><button class="secondary-button" data-apply-preset="${escapeHTML(preset.id)}" data-control>Start marching ↗</button><span class="muted">${preset.speed} groups/s</span></div></div></article>`;
    })
    .join("");
  $("combo-grid").innerHTML =
    presetCards +
    s.combos
      .map((combo, index) => {
        const colors = patternColors(combo, 40);
        const selected =
          s.scene === "sequence" &&
          s.combo === combo.name &&
          s.behavior === "idle";
        return `<article class="combo-card ${selected ? "selected" : ""}"><div class="combo-preview" aria-hidden="true">${colors.map((c) => `<span style="background:${boosted(c)}"></span>`).join("")}</div><div class="combo-info"><h3>${escapeHTML(combo.name)}</h3><p>${combo.colors.length} colors · ${combo.colors.reduce((a, c) => a + c.leds, 0)} groups per repeat</p><div class="combo-actions"><button class="secondary-button" data-apply-combo="${index}" data-control aria-label="Apply ${escapeHTML(combo.name)}">${selected ? "✓ Applied" : "Apply combo"}</button><button class="text-button" data-edit-combo="${index}" data-control aria-label="Edit ${escapeHTML(combo.name)}">Edit pattern ↗</button></div></div></article>`;
      })
      .join("");
  renderControls();
}
async function applyPreset(id) {
  const preset = state.combo_presets?.find((p) => p.id === id);
  if (!preset || !canControl()) return;
  const original = structuredClone(state.settings.combos);
  const combos = structuredClone(original);
  let combo = combos.find(
    (c) =>
      (c.name === preset.combo.name ||
        c.name.startsWith(preset.combo.name + " ")) &&
      JSON.stringify(c.colors) === JSON.stringify(preset.combo.colors),
  );
  if (!combo) {
    if (combos.length >= 32) {
      showToast(
        "The library is full. Edit a saved combo to use these colors.",
        true,
      );
      return;
    }
    combo = structuredClone(preset.combo);
    let suffix = 2;
    while (
      combos.some((c) => c.name.toLowerCase() === combo.name.toLowerCase())
    )
      combo.name = `${preset.combo.name} ${suffix++}`;
    combos.push(combo);
  }
  const changes = {
    combos,
    combo: combo.name,
    scene: "sequence",
    behavior: "idle",
    color_source: "palette",
    sequence_speed: preset.speed,
  };
  const expected = Object.fromEntries(
    Object.keys(changes).map((key) => [
      key,
      key === "combos" ? original : state.settings[key],
    ]),
  );
  try {
    await writeChanges(
      changes,
      expected,
      "Neon ants is marching. Adjust its speed in Studio.",
    );
    location.hash = "studio";
    setTimeout(
      () => $("selected-combo").scrollIntoView({ block: "center" }),
      100,
    );
  } catch (error) {
    showToast(error.message, true);
  }
}
// Compare paths without generating a test sound, changing settings, or sending
// another request. Sample each Pi status write once, independent of UI redraws.
let timingWindow = [], timingStart = 0, timingSource = "", pinnedTiming = null;
function sampleTiming(d, age, now) {
  const source = [state?.instance, d.pid, d.publisher?.pid, d.playback?.route].join("/");
  const last = timingWindow.at(-1);
  if (!Number.isFinite(age) || !Number.isFinite(d.updated_at)) {
    timingWindow = [];
    return;
  }
  if (!last || source !== timingSource || now - last.time > 1500) {
    timingWindow = [];
    timingSource = source;
    timingStart = now;
  } else if (last.stamp === d.updated_at) return;
  timingWindow.push({ time: now, stamp: d.updated_at, age });
  while (timingWindow[0].time < now - 10000) timingWindow.shift();
}

function renderComparison(d, now) {
  const samples = timingWindow.map((x) => x.age).sort((a, b) => a - b);
  const recent = samples.length && now - timingWindow.at(-1).time <= 1500;
  const ready = recent && now - timingStart >= 10000 && samples.length >= 20;
  const ms = (v) => Number.isFinite(v) ? numeric(v) + " ms" : "—";
  const percentile = (p) => ms(samples[Math.floor((samples.length - 1) * p)]);
  const values = ready ? [
    percentile(0.5), percentile(0.95),
    ms(d.publisher?.fresh ? d.publisher.ssh_p95_ms : null),
    numeric(d.render_fft_hz), ms(d.playback?.ms),
  ] : [];
  const labels = ["Pi wait · median", "Pi wait · p95", "SSH · p95", "Distinct FFT/s", "PipeWire"];
  $("compare-rows").innerHTML = labels.map((label, i) =>
    `<tr><th scope="row">${label}</th><td>${values[i] ?? "—"}</td><td>${pinnedTiming?.values[i] ?? "—"}</td></tr>`
  ).join("");
  const pin = $("pin-timing");
  pin.disabled = !pinnedTiming && !ready;
  pin.textContent = pinnedTiming ? "Clear baseline" : "Pin baseline";
  const note = pinnedTiming ? `Pinned at ${pinnedTiming.time}${pinnedTiming.route ? " · " + pinnedTiming.route : ""}. ` : "";
  $("compare-note").textContent = note + (!recent
    ? "Select Sound with a live FFT feed to measure Pi wait."
    : !ready
      ? `Collecting samples · ${Math.min(10, Math.floor((now - timingStart) / 1000))} of 10 s`
      : pinnedTiming
        ? "Allow 10 s after changing your connection or speaker."
        : "Pin these readings in this tab to compare Wi-Fi or speaker outputs.");
  pin.onclick = () => {
    pinnedTiming = pinnedTiming ? null : {
      values, time: new Date().toLocaleTimeString(), route: d.playback?.route,
    };
    if (pinnedTiming) timingWindow = [];
    renderComparison(d, performance.now());
  };
}

function renderSignal(live, d) {
  const receiving = live && d.spectrum === "receiving";
  const sound = state?.settings?.behavior === "sound";
  const levels =
    receiving && Array.isArray(d.spectrum_bands) ? d.spectrum_bands : [];
  const colors =
    state?.settings?.frequency_style === "punch" ? punchColors : bandColors;
  for (const container of [$("studio-bands"), $("signal-bands")])
    [...container.children].forEach((el, i) => {
      const value = Number.isFinite(levels[i]) ? clamp(levels[i], 0, 1) : 0;
      el.style.setProperty("--level", `${value * 100}%`);
      el.style.setProperty("--band-color", colors[i]);
      el.querySelector("output").textContent = receiving
        ? `${Math.round(value * 100)}%`
        : "—";
    });
  sampleSurface(sound && receiving ? levels : []);
  $("audio-state").textContent = receiving
    ? levels.some((v) => v > 0)
      ? "Following the music"
      : "Listening · quiet"
    : sound
      ? "Waiting for audio"
      : "Sound is in standby";
  $("spectrum-state").textContent = state?.demo
    ? "SIMULATED"
    : receiving
      ? "RECEIVING"
      : "WAITING";
  $("spectrum-reason").textContent = !connected
    ? "Studio connection unavailable."
    : !live
      ? "Engine telemetry unavailable."
      : d.spectrum_reason || "Select Sound to follow live audio.";
  const rms = live && Number.isFinite(d.rms) ? d.rms : null;
  $("rms-value").textContent =
    rms === null ? "—" : rms <= 0 ? "−∞" : numeric(20 * Math.log10(rms), 1);
  const now = performance.now();
  if (now - lastHistory >= 190) {
    history.push([
      now,
      rms === null
        ? null
        : rms <= 0
          ? -60
          : clamp(20 * Math.log10(rms), -60, 0),
    ]);
    lastHistory = now;
  }
  history = history.filter(([t]) => now - t < 20000);
  const age = sound && receiving && d.reaction_source === "spectrum" ? d.render_input_age_ms : null;
  sampleTiming(d, age, now);
  if (currentView !== "signal") return;
  renderComparison(d, now);
  const p = d.publisher;
  const fft = p
    ? p.fresh
      ? p.analysis_hz
      : null
    : state?.demo && receiving
      ? d.analysis_hz
      : null;
  const stages = [
    ["01 / AUDIO ANALYSIS", fft, "Hz", "Fresh frequency frames"],
    [
      "02 / PI DELIVERY",
      receiving ? d.spectrum_delivery_hz : null,
      "Hz",
      "Arriving over SSH",
    ],
    [
      "03 / LIGHT ENGINE",
      live ? d.render_fft_hz : null,
      "Hz",
      "Distinct frames consumed",
    ],
    [
      "04 / LED OUTPUT",
      live ? d.render_hz : null,
      "fps",
      "Rendered light frames",
    ],
  ];
  $("signal-path").innerHTML = stages
    .map(
      ([label, value, unit, note]) =>
        `<div class="path-node"><span class="eyebrow">${label}</span><div class="path-value"><strong>${numeric(value)}</strong><small>${unit}</small></div><p>${note}</p></div>`,
    )
    .join("");
  $("render-age").textContent = Number.isFinite(age) ? `${numeric(age)} ms` : "—";
  $("link-p95").textContent = connected && p?.fresh && Number.isFinite(p.ssh_p95_ms)
    ? `${numeric(p.ssh_p95_ms)} ms` : "—";
  const playback = connected && Number.isFinite(d.playback?.ms) ? d.playback : null;
  $("playback-route").textContent = playback ? `PipeWire · ${playback.route}` : "PipeWire output";
  $("playback-ms").textContent = playback ? `${numeric(playback.ms)} ms` : "—";
  $("timing-rows").innerHTML = (
    state?.timings || [
      ["FFT compute", null, null],
      ["FFT SSH round trip", null, null],
      ["Pi FFT data age", null, null],
    ]
  )
    .map(
      ([name, current, average]) =>
        `<tr><td>${escapeHTML(name)}</td><td>${connected ? numeric(current) : "—"}</td><td>${connected ? numeric(average) : "—"}</td></tr>`,
    )
    .join("");
  const outputs = Array.isArray(d.output_gpios)
    ? d.output_gpios.map((p) => `GPIO ${p}`).join(" · ")
    : "Unknown";
  const rows = [
    [
      "Preview output",
      live && Array.isArray(d.output_gpios) && d.output_gpios.length
        ? `Garage · GPIO ${d.output_gpios[0]}`
        : "Unknown",
    ],
    [
      "Addressable groups",
      `${layout().blocks}${layout().known ? "" : " (assumed)"}`,
    ],
    ["Engine outputs", live ? outputs : "Unknown"],
    ["Buffer target", receiving ? `${d.spectrum_buffer_ms ?? "—"} ms` : "—"],
    ["SSH host", state?.demo ? "Simulation" : state?.host || "—"],
    [
      "Engine uptime",
      live && Number.isFinite(d.uptime_seconds)
        ? duration(d.uptime_seconds)
        : "—",
    ],
  ];
  $("hardware-details").innerHTML = rows
    .map(([key, value]) => `<dt>${key}</dt><dd>${escapeHTML(value)}</dd>`)
    .join("");
  $("connection-details").replaceChildren();
  const notes = [
    state?.connection,
    d.settings_error,
    d.control_error && !d.control_connected ? d.control_error : "",
    d.audio_graph?.error,
    d.publisher?.problem,
    d.strip_count > 1
      ? "The engine reports multiple configured outputs. Only the first output is shown in this studio."
      : "",
  ];
  for (const note of notes.filter(Boolean)) {
    const el = document.createElement("p");
    el.textContent = note;
    $("connection-details").append(el);
  }
  if (document.querySelector(".diagnostics").open)
    $("raw-status").textContent = JSON.stringify(d, null, 2);
}
function duration(seconds) {
  const minutes = Math.floor(seconds / 60);
  return minutes < 60
    ? `${minutes}m`
    : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}

for (const el of $$("[data-setting]")) {
  let before = Number(el.value);
  el.addEventListener("pointerdown", () => {
    before = Number(el.value);
    editing.add(el.id);
  });
  el.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      el.value = before;
      el.dispatchEvent(new Event("input"));
      editing.delete(el.id);
      el.blur();
    } else if (
      [
        "ArrowLeft",
        "ArrowRight",
        "ArrowUp",
        "ArrowDown",
        "Home",
        "End",
        "PageUp",
        "PageDown",
      ].includes(event.key)
    ) {
      if (!editing.has(el.id)) before = Number(el.value);
      editing.add(el.id);
    }
  });
  el.addEventListener("input", () => {
    editing.add(el.id);
    const value = Number(el.value),
      key = el.dataset.setting;
    updateRange(el.id, value, key === "sections_hz" ? " Hz" : "");
    queueChanges({
      [key]: key === "brightness" ? Math.round((value / 100) * 255) : value,
    });
  });
  el.addEventListener("change", () => {
    editing.delete(el.id);
    clearTimeout(writeTimer);
    flushChanges();
  });
  el.addEventListener("blur", () => {
    editing.delete(el.id);
  });
  el.addEventListener("pointercancel", () => {
    editing.delete(el.id);
  });
}
window.addEventListener("pointerup", () => {
  for (const key of [...editing]) if (key !== "custom") editing.delete(key);
});
document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button || button.disabled) return;
  if ("brightness" in button.dataset)
    queueChanges({
      brightness: Math.round((Number(button.dataset.brightness) * 255) / 100),
    });
  if (button.dataset.sequenceSpeed !== undefined)
    queueChanges({ sequence_speed: Number(button.dataset.sequenceSpeed) });
  if (button.dataset.applyPreset) applyPreset(button.dataset.applyPreset);
  if (button.dataset.mode)
    queueChanges(
      button.dataset.mode === "sound"
        ? { behavior: "sound", color_source: "spectrum" }
        : { behavior: "idle" },
    );
  if (button.dataset.effect)
    queueChanges({
      frequency_style: button.dataset.effect,
      color_source: "spectrum",
      behavior: "sound",
    });
  if (button.dataset.palette) {
    queueChanges(
      {
        scene: button.dataset.palette,
        behavior: "idle",
        color_source: "palette",
      },
      `${palettes.find((p) => p.id === button.dataset.palette).name} atmosphere applied`,
    );
    if (["custom", "workshop"].includes(button.dataset.palette)) {
      location.hash = "studio";
      setTimeout(
        () =>
          $(
            button.dataset.palette === "custom"
              ? "custom-controls"
              : "white-controls",
          ).scrollIntoView({
            block: "center",
            behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
              ? "instant"
              : "smooth",
          }),
        250,
      );
    }
  }
  if (button.dataset.applyCombo !== undefined)
    queueChanges(
      {
        combo: state.settings.combos[Number(button.dataset.applyCombo)].name,
        scene: "sequence",
        behavior: "idle",
        color_source: "palette",
      },
      "Color combo applied",
    );
  if (button.dataset.editCombo !== undefined)
    openCombo(Number(button.dataset.editCombo));
  if (button.dataset.close) $(button.dataset.close).close();
});
$("help-open").addEventListener("click", () => $("help-dialog").showModal());
$("inspect-strip").addEventListener("click", () => {
  renderInspector(liveColors());
  $("strip-dialog").showModal();
});
$("new-combo").addEventListener("click", () => openCombo());
$("edit-selected").addEventListener("click", () =>
  openCombo(
    state.settings.combos.findIndex((c) => c.name === state.settings.combo),
  ),
);
for (const dialog of $$("dialog"))
  dialog.addEventListener("click", (event) => {
    if (event.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (
      event.clientX < r.left ||
      event.clientX > r.right ||
      event.clientY < r.top ||
      event.clientY > r.bottom
    )
      dialog.close();
  });
for (const id of ["custom-picker", "custom-hex"]) {
  $(id).addEventListener("input", () => {
    editing.add("custom");
    const value = $(id).value;
    if (validColor(value))
      $(id === "custom-picker" ? "custom-hex" : "custom-picker").value = value;
  });
}
$("custom-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const color = $("custom-hex").value;
  if (!validColor(color)) return;
  queueChanges(
    { color, scene: "custom", color_source: "palette", behavior: "idle" },
    "Your color, applied",
  );
  editing.delete("custom");
});

function patternColors(combo, count, offset = 0) {
  const pattern = combo.colors.flatMap((c) =>
    Array(clamp(Number(c.leds) || 1, 1, 2000)).fill(
      validColor(c.color) ? c.color : "#000000",
    ),
  );
  return Array.from(
    { length: count },
    (_, i) =>
      pattern[
        (((i - Math.floor(offset)) % pattern.length) + pattern.length) %
          pattern.length
      ] || "#000000",
  );
}
function blockMarkup(colors) {
  return colors
    .map(
      (color, i) =>
        `<span class="${color === "#000000" ? "off" : ""}" style="background:${boosted(color)}" title="Group ${i + 1}: ${color}" aria-label="Group ${i + 1}: ${color}">${color === "#000000" ? "×" : ""}</span>`,
    )
    .join("");
}
function renderInspector(colors) {
  const key = colors.join("");
  if (key !== lastInspector || !$("full-strip").children.length) {
    $("full-strip").innerHTML = blockMarkup(colors);
    lastInspector = key;
  }
  $("full-strip-note").textContent = colors.length
    ? `Strip · ${colors.length} groups · ${state?.demo ? "simulated" : "live"} output`
    : "Live output unavailable. No cached output is shown.";
}
function openCombo(index = null) {
  if (!canControl()) return;
  const s = state.settings;
  if (index === null && s.combos.length >= 32) {
    showToast("Your library has 32 combos. Edit an existing one.", true);
    return;
  }
  const combo =
    index === null
      ? {
          name: "",
          colors: [
            { color: "#d987c7", leds: 10 },
            { color: "#70dbc4", leds: 10 },
          ],
        }
      : structuredClone(s.combos[index]);
  draft = {
    index,
    combo,
    original: structuredClone(s.combos),
    speed: s.sequence_speed ?? 0,
    originalSpeed: s.sequence_speed ?? 0,
    phase: 0,
    lastFrame: performance.now(),
    lastOffset: -1,
  };
  $("combo-speed").value = draft.speed;
  renderDraftSpeed();
  $("combo-name").value = combo.name;
  $("combo-title").textContent =
    index === null ? "Make something yours." : "A little fine-tuning.";
  $("combo-error").hidden = true;
  $("combo-dialog").querySelector(".dialog-footer p").innerHTML = state.demo
    ? "Repeats from the first block.<br>Saved only to this demo."
    : "Repeats from the first block.<br>Saved to your Pi when applied.";
  renderRuns();
  renderDraft();
  $("combo-dialog").showModal();
}
function renderRuns() {
  $("color-runs").innerHTML = draft.combo.colors
    .map(
      (run, i) =>
        `<div class="color-run" data-index="${i}"><span class="run-number">${String(i + 1).padStart(2, "0")}</span><input type="color" value="${validColor(run.color) ? run.color : "#000000"}" data-run-color aria-label="Color ${i + 1}"><input type="text" value="${escapeHTML(run.color)}" data-run-hex aria-label="Hex color ${i + 1}" pattern="#[0-9a-fA-F]{6}" maxlength="7" required spellcheck="false"><input type="number" value="${run.leds}" data-run-blocks aria-label="Block size ${i + 1}" min="1" max="2000" required><button type="button" data-move="-1" aria-label="Move color ${i + 1} up" ${i === 0 ? "disabled" : ""}>↑</button><button type="button" data-move="1" aria-label="Move color ${i + 1} down" ${i === draft.combo.colors.length - 1 ? "disabled" : ""}>↓</button><button type="button" data-remove aria-label="Remove color ${i + 1}" ${draft.combo.colors.length === 1 ? "disabled" : ""}>×</button></div>`,
    )
    .join("");
  $("add-color").disabled = draft.combo.colors.length >= 32;
}
function renderDraft() {
  const n = layout().blocks;
  $("draft-strip").innerHTML = blockMarkup(
    patternColors(draft.combo, n, draft.phase),
  );
  const cycle = draft.combo.colors.reduce(
    (sum, c) => sum + (Number(c.leds) || 1),
    0,
  );
  $("draft-count").textContent =
    `Strip · ${n} groups${layout().known ? "" : " (assumed)"}`;
  $("draft-note").textContent =
    `${cycle} groups per cycle. ${cycle > n ? "Only part of the cycle fits on the strip at once." : `Repeats ${numeric(n / cycle, 1)} times across the strip.`} This is a draft; your lights have not changed.`;
}
function renderDraftSpeed() {
  $("combo-speed-value").textContent = speedLabel(draft.speed);
  $("combo-speed").style.setProperty("--fill", `${(draft.speed / 12) * 100}%`);
  $("combo-speed").setAttribute("aria-valuetext", speedLabel(draft.speed));
}
$("combo-speed").addEventListener("input", () => {
  draft.speed = Number($("combo-speed").value);
  draft.lastFrame = performance.now();
  renderDraftSpeed();
});
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
setInterval(() => {
  if (!draft || !$("combo-dialog").open) return;
  const now = performance.now(),
    dt = (now - draft.lastFrame) / 1000;
  draft.lastFrame = now;
  if (document.hidden || reducedMotion.matches || draft.speed === 0) return;
  const cycle = draft.combo.colors.reduce(
    (sum, c) => sum + (Number(c.leds) || 1),
    0,
  );
  draft.phase = (draft.phase + dt * draft.speed) % cycle;
  const offset = Math.floor(draft.phase);
  if (offset !== draft.lastOffset) {
    draft.lastOffset = offset;
    renderDraft();
  }
}, 33);
$("color-runs").addEventListener("input", (event) => {
  const row = event.target.closest("[data-index]");
  if (!row) return;
  const run = draft.combo.colors[Number(row.dataset.index)],
    el = event.target;
  if ("runColor" in el.dataset) {
    run.color = el.value;
    row.querySelector("[data-run-hex]").value = el.value;
  }
  if ("runHex" in el.dataset) {
    run.color = el.value;
    if (validColor(el.value))
      row.querySelector("[data-run-color]").value = el.value;
  }
  if ("runBlocks" in el.dataset) run.leds = Number(el.value);
  renderDraft();
});
$("color-runs").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button || button.disabled) return;
  const i = Number(button.closest("[data-index]").dataset.index),
    runs = draft.combo.colors;
  if ("remove" in button.dataset) runs.splice(i, 1);
  else {
    const j = i + Number(button.dataset.move);
    [runs[i], runs[j]] = [runs[j], runs[i]];
  }
  renderRuns();
  renderDraft();
});
$("add-color").addEventListener("click", () => {
  if (draft.combo.colors.length < 32) {
    draft.combo.colors.push({ color: "#d9f879", leds: 10 });
    renderRuns();
    renderDraft();
  }
});
$("set-all").addEventListener("click", () => {
  if (!$("all-blocks").reportValidity()) return;
  const n = Number($("all-blocks").value);
  if (!Number.isInteger(n) || n < 1 || n > 2000) return;
  draft.combo.colors.forEach((c) => (c.leds = n));
  renderRuns();
  renderDraft();
});
$("combo-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!draft) return;
  const name = $("combo-name").value.trim();
  const error = $("combo-error");
  const problem = !name
    ? "Give your combo a name."
    : draft.original.some(
          (c, i) =>
            i !== draft.index && c.name.toLowerCase() === name.toLowerCase(),
        )
      ? "Another combo already has that name."
      : draft.combo.colors.some(
            (c) =>
              !validColor(c.color) ||
              !Number.isInteger(c.leds) ||
              c.leds < 1 ||
              c.leds > 2000,
          )
        ? "Use valid hex colors and whole block sizes from 1 to 2000."
        : null;
  if (problem) {
    error.textContent = problem;
    error.hidden = false;
    return;
  }
  const combos = structuredClone(draft.original),
    combo = { name, colors: draft.combo.colors };
  if (draft.index === null) combos.push(combo);
  else combos[draft.index] = combo;
  const changes = {
    combos,
    combo: name,
    scene: "sequence",
    behavior: "idle",
    color_source: "palette",
    sequence_speed: draft.speed,
  };
  const expected = Object.fromEntries(
    Object.keys(changes).map((key) => [
      key,
      key === "combos"
        ? draft.original
        : key === "sequence_speed"
          ? draft.originalSpeed
          : state.settings[key],
    ]),
  );
  try {
    await writeChanges(
      changes,
      expected,
      "Your pattern is saved and lighting the room",
    );
    $("combo-dialog").close();
  } catch (e) {
    error.textContent = e.message.includes("another window")
      ? "The combo library changed, or its scroll speed was adjusted in another window. Your draft is still here. Copy any changes you need, then reopen the editor to use the latest settings."
      : e.message;
    error.hidden = false;
  }
});

function canvasContext(canvas) {
  const r = canvas.getBoundingClientRect(),
    scale = Math.min(devicePixelRatio || 1, 2);
  if (!r.width || !r.height) return null;
  const w = Math.round(r.width * scale),
    h = Math.round(r.height * scale);
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  return { ctx, w: r.width, h: r.height };
}
let graphsDirty = true;
function requestPaint(cameraOnly = false) {
  if (cameraOnly !== true) graphsDirty = true;
  if (paintQueued || document.hidden) return;
  paintQueued = true;
  requestAnimationFrame(() => {
    paintQueued = false;
    if (currentView === "studio") {
      drawRoom();
      if (graphsDirty && !document.fullscreenElement && !$("sound-controls").hidden) drawSurface();
      graphsDirty = false;
    }
    if (currentView === "signal") drawHistory();
  });
}
const resizeObserver = new ResizeObserver(requestPaint);
resizeObserver.observe($("room-canvas"));
resizeObserver.observe($("workshop"));
resizeObserver.observe($("history-canvas"));
resizeObserver.observe($("surface"));
// Approximate distances from the controller, projected onto the 2042 × 770
// panorama. Extra vertices follow the edges of the beam and window trim.
const route = [
  [0, 1639, 487],
  [0.135, 1639, 199],
  [0.15, 1563, 223],
  [0.35, 1180, 217],
  [0.46, 949, 217],
  [0.64, 592, 224],
  [0.66, 568, 246],
  [0.68, 533, 245],
  [0.70, 533, 281],
  [0.84, 315, 278],
  [1, 314, 475],
];
const garagePhoto = $("garage-photo");
const garage = $("garage");
const expandGarage = $("expand-garage");
expandGarage.hidden = !document.fullscreenEnabled;
expandGarage.addEventListener("click", async () => {
  try {
    await garage.requestFullscreen();
  } catch {
    expandGarage.hidden = true;
  }
});
garage.addEventListener("click", () => {
  if (!spatial && document.fullscreenElement === garage) document.exitFullscreen();
});

// Use the unlit panorama as a reflectance mask. Wood grain and bright
// hardware catch more light than the open door and the gaps between studs.
// Read pixels only once, never on the live frame path.
let reflectance;
function prepareGarage() {
  if (!garagePhoto.naturalWidth || reflectance) return;
  const mask = document.createElement("canvas");
  mask.width = garagePhoto.naturalWidth;
  mask.height = garagePhoto.naturalHeight;
  const ctx = mask.getContext("2d");
  ctx.drawImage(garagePhoto, 0, 0);
  const pixels = ctx.getImageData(0, 0, mask.width, mask.height);
  const d = pixels.data;
  for (let i = 0; i < d.length; i += 4) {
    const luminance = 0.3 * d[i] + 0.6 * d[i + 1] + 0.1 * d[i + 2];
    d[i + 3] = Math.min(255, 3.2 * luminance);
  }
  ctx.putImageData(pixels, 0, 0);
  // Preserve the independent light sources and the distant exterior.
  ctx.globalCompositeOperation = "destination-out";
  ctx.fillStyle = "rgba(0, 0, 0, .87)";
  for (const outline of [
    "M1398 41 L1637 67 L1605 117 L1378 92 Z", // Heater elements
    "M1700 282 L1779 262 L1792 432 L1712 432 Z", // Monitor
    "M211 527 L226 500 L240 527 Z", // Tail light
    "M820 344 H1284 V590 H820 Z", // Open doorway
  ]) ctx.fill(new Path2D(outline));
  reflectance = mask;
  requestPaint();
}
garagePhoto.addEventListener("load", prepareGarage);
prepareGarage();

const directionKey = "studio.windowFirst";
let windowFirst = false;
try {
  windowFirst = localStorage.getItem(directionKey) === "true";
} catch { /* Storage can be disabled in private windows. */ }

function updateDirection() {
  $("direction").textContent = windowFirst ? "Window → Bench" : "Bench → Window";
  $("mini-strip").dir = windowFirst ? "ltr" : "rtl";
  requestPaint();
}
$("direction").addEventListener("click", () => {
  windowFirst = !windowFirst;
  try {
    localStorage.setItem(directionKey, String(windowFirst));
  } catch { /* Keep the preference for this session. */ }
  updateDirection();
});
updateDirection();

// Average neighboring groups for indirect lighting. Preserve the individual
// commands for the strip itself, including unlit gaps in marching patterns.
function illuminate(ctx, segments) {
  const stride = Math.ceil(segments.length / 44);
  for (let i = 0; i < segments.length; i += stride) {
    const bucket = segments.slice(i, i + stride);
    const { a: [x, y] } = bucket[Math.floor(bucket.length / 2)];
    const rgb = [0, 1, 2].map((channel) => Math.round(
      bucket.reduce((sum, { led }) => sum + led.rgb[channel] * led.power, 0) /
        bucket.length,
    ));
    if (!rgb.some(Boolean)) continue;
    const color = rgb.join(",");
    const radius = x > 1500 || x < 570 ? 490 : 330;
    const glow = ctx.createRadialGradient(x, y, 0, x, y, radius);
    glow.addColorStop(0, `rgba(${color},.43)`);
    glow.addColorStop(.12, `rgba(${color},.18)`);
    glow.addColorStop(.47, `rgba(${color},.05)`);
    glow.addColorStop(1, `rgba(${color},0)`);
    ctx.fillStyle = glow;
    ctx.fillRect(x - radius, y - radius, 2 * radius, 2 * radius);
  }
  if (reflectance) {
    ctx.globalCompositeOperation = "destination-in";
    ctx.drawImage(reflectance, 0, 0);
  }
}

let workshop, spatial = false;
const spatialCanvas = $("workshop");
function selectCamera(use3D) {
  spatial = !!(workshop && use3D);
  garage.classList.toggle("spatial", spatial);
  $("orbit-tools").hidden = spatialCanvas.hidden = !spatial;
  $("spatial").setAttribute("aria-pressed", String(spatial));
  $("photo").setAttribute("aria-pressed", String(!spatial));
  $("room-canvas").setAttribute("aria-hidden", String(spatial));
  if (!spatial) prepareGarage();
  requestPaint();
}
function cameraFallback() {
  workshop = null;
  $("camera-mode").hidden = true;
  selectCamera(false);
}
$("exit-camera").onclick = () => document.exitFullscreen();
for (const id of ["spatial", "photo"]) {
  $(id).onclick = () => {
    selectCamera(id === "spatial");
    try { localStorage.setItem("studio.camera", id); } catch { /* session only */ }
  };
}
// Lighting controls and the original photo work even without WebGL or JS modules for 3D.
async function loadGarage() {
  try {
    const { createGarage } = await import("./garage.js");
    const context = spatialCanvas.getContext("webgl2", { antialias: false, alpha: false });
    if (!context) return cameraFallback();
    workshop = createGarage(spatialCanvas, context, () => requestPaint(true));
    spatialCanvas.addEventListener("webglcontextlost", cameraFallback, { once: true });
    $("camera-mode").hidden = false;
    let use3D = true;
    try { use3D = localStorage.getItem("studio.camera") !== "photo"; } catch { /* optional */ }
    selectCamera(use3D);
  } catch (error) {
    console.warn("Garage preview switched to the panorama", error);
    cameraFallback();
  }
}
loadGarage();

function drawRoom() {
  if (spatial) {
    const colors = liveColors();
    if (windowFirst) colors.reverse();
    const d = state?.status;
    const bands = colors.length && d?.spectrum === "receiving" && state.settings?.behavior === "sound"
      ? d.spectrum_bands : [];
    try {
      workshop.draw(colors, bands);
      return;
    } catch (error) {
      console.warn("Garage renderer unavailable", error);
      cameraFallback();
    }
  }
  const c = canvasContext($("room-canvas"));
  if (!c) return;
  const { ctx, w, h } = c;
  ctx.clearRect(0, 0, w, h);
  const colors = liveColors();
  if (!colors.length) return;
  if (windowFirst) colors.reverse();
  const leds = colors.map((hex) => {
    const raw = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const peak = Math.max(...raw);
    // Compress brightness for legibility without turning a quiet passage
    // into a full-power wash. Zero always stays off.
    const rgb = raw.map((v) => Math.round(255 * v / (peak || 1)));
    return { rgb, color: `rgb(${rgb.join(",")})`, power: (peak / 255) ** 0.38 };
  });
  if (!leds.some((led) => led.power)) return;
  const n = leds.length;
  const segments = [];
  for (let k = 1; k < route.length; k++) {
    const [start, x, y] = route[k - 1];
    const [end, u, v] = route[k];
    const point = (t) => {
      const fraction = (t - start) / (end - start);
      return [x + (u - x) * fraction, y + (v - y) * fraction];
    };
    for (let i = Math.floor(start * n); i < end * n; i++) {
      const a = point(Math.max(start, i / n));
      const b = point(Math.min(end, (i + 1) / n));
      segments.push({ a, b, led: leds[i] });
    }
  }
  ctx.save();
  ctx.scale(w / 2042, h / 770);
  ctx.globalCompositeOperation = "lighter";
  illuminate(ctx, segments);
  ctx.globalCompositeOperation = "screen";
  ctx.lineCap = "round";
  // The tools in front of the bench obscure the bottom of the drop.
  ctx.beginPath();
  ctx.rect(0, 0, 2042, 770);
  ctx.rect(1610, 428, 55, 70);
  ctx.clip("evenodd");
  for (const [width, alpha] of [[60, .038], [30, .09], [15, .22], [8, .64], [3.5, 1]]) {
    ctx.lineWidth = width;
    for (const { a, b, led } of segments) {
      if (!led.power) continue;
      ctx.globalAlpha = alpha * led.power;
      ctx.strokeStyle = width === 3.5 ? "#f4ffff" : led.color;
      ctx.beginPath();
      ctx.moveTo(...a);
      ctx.lineTo(...b);
      ctx.stroke();
    }
  }
  ctx.restore();
}
// Last four seconds of band levels. The perspective grid interpolates the
// six measured bands, with the latest sample nearest the viewer.
const slices = [];
function sampleSurface(levels) {
  const now = performance.now();
  while (slices.length && now - slices[0].time > 4000) slices.shift();
  if (levels.length !== bandNames.length) {
    slices.length = 0;
    return;
  }
  if (slices.length && now - slices.at(-1).time < 80) return;
  slices.push({
    time: now,
    levels: levels.map((v) => Number.isFinite(v) ? clamp(v, 0, 1) : 0),
  });
}

function drawSurface() {
  const c = canvasContext($("surface"));
  if (!c) return;
  const { ctx, w, h } = c;
  ctx.clearRect(0, 0, w, h);
  const colors = state?.settings?.frequency_style === "punch" ? punchColors : bandColors;
  const gradient = ctx.createLinearGradient(0, 0, w, 0);
  colors.forEach((color, i) => gradient.addColorStop((i + 0.5) / 6, color));
  const now = slices.at(-1)?.time || 0;
  $("surface-state").textContent = !slices.length ? "No signal"
    : reducedMotion.matches ? "Current levels" : "4 s history";
  const rows = reducedMotion.matches ? slices.slice(-1) : slices;
  function project(x, value, depth) {
    const zoom = 1 / (1 + depth * 0.44);
    return [
      w * (0.5 + (x - 0.5) * zoom),
      h * (0.96 - (depth * 0.74 + Math.sqrt(value) * 0.63) * zoom),
    ];
  }
  ctx.save();
  ctx.strokeStyle = "#9cb8da24";
  ctx.lineWidth = 0.8;
  ctx.beginPath();
  for (let i = 0; i <= 24; i++) {
    ctx.moveTo(...project(i / 24, 0, 1));
    ctx.lineTo(...project(i / 24, 0, 0));
    ctx.moveTo(...project(0, 0, i / 24));
    ctx.lineTo(...project(1, 0, i / 24));
  }
  ctx.stroke();
  let previous;
  for (const row of rows) {
    const depth = (now - row.time) / 4000;
    const values = [0, ...row.levels, 0];
    const points = [];
    // Anchor the six band centers above their meters, taper at the edges.
    for (let j = 0; j <= 96; j++) {
      const x = j / 96;
      const u = x < 1 / 12 ? 12 * x : x > 11 / 12 ? 12 * x - 5 : 6 * x + 0.5;
      const k = Math.min(6, Math.floor(u));
      const mix = (1 - Math.cos(Math.PI * (u - k))) / 2;
      points.push(project(x, values[k] * (1 - mix) + values[k + 1] * mix, depth));
    }
    const edge = new Path2D();
    edge.moveTo(...points[0]);
    for (let j = 1; j < points.length; j++) edge.lineTo(...points[j]);
    const face = new Path2D(edge);
    face.lineTo(...project(1, 0, 0));
    face.lineTo(...project(0, 0, 0));
    face.closePath();
    ctx.globalAlpha = 0.2;
    ctx.fillStyle = "#0c101b";
    ctx.fill(face);
    ctx.globalAlpha = 0.026;
    ctx.fillStyle = gradient;
    ctx.fill(face);
    ctx.strokeStyle = gradient;
    if (previous) {
      ctx.globalAlpha = 0.42 * (1 - depth);
      ctx.beginPath();
      for (let j = 0; j <= 96; j += 2) {
        ctx.moveTo(...previous[j]);
        ctx.lineTo(...points[j]);
      }
      ctx.stroke();
    }
    ctx.globalAlpha = 0.15 + 0.85 * (1 - depth);
    if (depth === 0) {
      ctx.shadowColor = "#a6bfff99";
      ctx.shadowBlur = 10;
      ctx.lineWidth = 2;
    }
    ctx.stroke(edge);
    previous = points;
  }
  ctx.restore();
}

function drawHistory() {
  const c = canvasContext($("history-canvas"));
  if (!c) return;
  const { ctx, w, h } = c;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = "#80916822";
  ctx.lineWidth = 1;
  for (let i = 0; i < 4; i++) {
    const y = 8 + ((h - 16) * i) / 3;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }
  const now = performance.now(),
    points = history.filter(([, v]) => v !== null);
  if (!points.length) return;
  ctx.beginPath();
  let started = false,
    previous = null;
  for (const [t, value] of history) {
    if (value === null) {
      started = false;
      previous = null;
      continue;
    }
    const x = w * (1 - (now - t) / 20000),
      y = h - 8 - ((value + 60) / 60) * (h - 16);
    if (!started || (previous !== null && t - previous > 800)) {
      ctx.moveTo(x, y);
      started = true;
    } else ctx.lineTo(x, y);
    previous = t;
  }
  ctx.strokeStyle = "#6be5cc";
  ctx.lineWidth = 1.7;
  ctx.stroke();
}

document
  .querySelector(".diagnostics")
  .addEventListener("toggle", () => render());
setView();
connect();
