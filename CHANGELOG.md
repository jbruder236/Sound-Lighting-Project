# Version notes

## Unreleased · Garage Studio

- Merge Garage Studio, the terminal dashboard and the spectrum publisher into
  `master`. Keep the portfolio in its own repository. Remove the original
  experiments from the working tree and preserve them in Git history.
- Allow the hardware-free demo to start and save settings on Windows without
  loading Linux audio account details or applying Unix file permissions.
  Apply the pulse setting on the first Flow frame even if the system clock
  has not advanced since the previous snapshot.

- Adapt the Pi playback target to observed jitter, bound queued sender age to
  two FFT hops, and speed up color changes and brightness control. Blackout
  now bypasses the master fade. Keep the existing single-output PWM options.
- Let both capture and SSH finish cleaning up their subprocesses when the
  publisher stops, even if one finishes before the other.
- Report receipt-to-render time for the actual selected frame, 10-second
  SSH p95, and the selected Garage sink’s PipeWire playback estimate. Pin
  a timing sample in Signal to compare connections or speaker outputs.
- Rebuild the Three.js garage from the installation’s layout. Four camera
  positions show the exposed bike frame, the red tourer, the workbench and
  the driveway. Use 3D throughout, with a taller view on portrait displays.
  Widen the aisle, fit the ladder against the studs, and hang the heater
  level from its joist. Keep strip inspection and controls available during
  WebGL loss and redraw the room when the context returns.
- Replace Flow’s travel limit with separate **Color motion** and **Brightness
  pulse** sliders. Both run from 0 to 100% and start at 50%. **Balanced**
  restores both in one click. Existing files with a travel limit load with
  these defaults and keep their master brightness and other settings.
- Let the mix reshape the whole gradient, with smooth limits on rapid changes.
  Give local accents a quick rise and a slower release. Hold short gaps,
  preserve the pulse in the preview and fade through FFT loss or recovery.
  Keep the capture and LED cadence.
- Model the bend in the LED run above the window. Separate individual strip
  commands from their near and far reflections. Cache lighting between moves
  and refine large views when the camera settles.
- Add a smoother four-second Surface plot and a Stereo display with segmented
  meters and peak hold. Animate the display between readings while preserving
  the original band percentages and lighting response.
- Add the Neon ants preset: one group each of `#540d6e`, `#3bceac`, and
  `#ee4266`, with persistent 0–12 groups/s scrolling, pause/resume without
  phase jumps, and a moving draft preview. Keep whole-group colors crisp and
  wrap the repeating pattern correctly at the end of a 100-group strip.
- Add a standalone browser lighting studio: an architectural live preview,
  visual atmosphere palettes, live intensity controls, four sound effects,
  a draft-first color-combo workshop, and separate signal diagnostics.
- Share one persistent SSH backend across browser windows, with acknowledged
  writes, conflict detection, bounded live updates, and no offline replay.
- Include a hardware-free persistent demo, responsive layouts, and a separate
  Chrome launcher/systemd user service. The existing TUI and Pi engine remain
  independently runnable; installation does not restart the lights or audio.
- Validate the HTTP/WebSocket contract and Chromium workflows, including
  multi-window edits, stale drafts, blackout, persistence, and reconnection.

## 1.2.0-dev · explicit modes and compact timing

- Support strip 1 alone on its existing GPIO18 PWM connection, with a persistent
  single-strip override and 100-block telemetry for the current installation.
- Make previews easier to read at low brightness with large, separated cells,
  boosted display colors, brighter row numbers, and explicit off markers.
  Add per-color block-size −/+ controls and a Set all shortcut in the combo editor.
- Add saved custom color combos in Standby: choose the number of colors, LED
  blocks per color, color order, and names, with draft preview and Apply/Cancel.
  Repeat patterns separately on each strip and preserve single-color Custom.
- Show every addressable block in design and live output previews, wrapping
  without sampling; include both strips and master brightness in live output.
- Expand SSH message limits to fit the maximum combo library and strip output.
- Remove Auto mode, its shortcut/CLI, timeout setting, and timed transitions.
  Older saved Auto settings migrate to Sound; saved brightness and effects stay intact.
- Standby owns palette/color/white controls; Sound offers Flow, Warble, and Punch.
  Hide panels and keyboard shortcuts that do not apply to the selected mode.
- Add current and 10-second rolling-average FFT compute, FFT SSH round-trip,
  and Pi FFT data-age statistics. Do not count missing observations as zero.
- Separate laptop FFT, Pi Bluetooth PCM, and IP/SSH health. Collapse raw
  diagnostics and remove the duplicate audio meter and repeated timing rows.

## Experimental · feature/spectral-color

**Connection diagnostics:** Separate laptop capture/FFT, feature SSH, Pi receipt,
dashboard SSH, and Bluetooth/engine states. Keep bounded local fault history and
process errors; expire cached FFT telemetry during dashboard stalls. Updating
code requires restarting the publisher and reopening the dashboard.

**FFT recovery:** Delayed acknowledgements get up to 900 ms to return; rejected
packets use the next challenge without a five-second reconnect. Receiver expiry
and stale-feature fallback stay unchanged. Wide music charts now show all six
band percentages alongside their frequency ranges.

**Relative RMS:** The last 20 seconds of average RMS sit at the graph midpoint;
twice that average reaches the top. Silence remains zero; numeric levels stay
absolute. Larger Mode buttons, Effect controls hidden in Standby, slider-only
brightness, and Link moved below Sound simplify the controls.

**Compact controls:** Color picker alongside the palette; exact brightness beside
its label; shorter sliders and less padding. Link details use the space below the
light panel. Music meters regain solid fills and stronger gradients. The dotted
RMS trace emphasizes peaks on a fixed −46 to −16 dBFS visual scale, preserving
short peaks when samples share a column. Numeric measurements remain unchanged.

**Chart polish:** Fine dotted charts, btop’s sound gradient, and softer musical
band hues replace solid blocks. Meters respond with 15 ms attack and 90 ms
release. Brief redraw delays no longer create false silence spikes in the sound
history. Lighting behavior and saved controls stay unchanged.

**Warble:** Flow’s balanced musical colors with gentle ripples from the center of
each physical strip. Tone shapes ripple speed; shading stays within 18% and
master brightness still caps output. Quiet dimming and standby remain automatic.

**One-click effects:** Palette / Flow / Warble / Punch sit together above the
colorway. Mode remains Standby / Sound / Auto. Punch intensity lives beside its
selection; warm/cool appears for White. Live music sits beside the controls in
wide windows, with clear effect names in the status line.

**Bouncier meters:** Fresh FFT features stream to the dashboard at up to 20 Hz,
independently of the 5 Hz engine status. Fast attack, short release, fractional
blocks, subtle ridges, and falling peaks keep a crisp terminal feel. No extra Pi FFT.

**Sound graph:** Five updates per second and a 12-second scrolling window.
A fixed dB scale, 32 vertical steps, averaged narrow buckets, and subtle ridges
make movement finer without rescaling the whole graph when one peak arrives.
Telemetry now updates at 5 Hz in every lighting mode; LED behavior is unchanged.

**Flow:** Now uses the Punch engine at a fixed 45%. The separate Punch slider
keeps its saved amount. Controls and layout are unchanged.

**Low-Punch fix:** Low values now slow color changes independently of the fast
brightness attack. Frequency smoothing, a hue speed limit, and holding ambiguous
mixed colors prevent rapid palette flips. Gentler brightness/spatial contrast
reduces flicker; missing features fade to the standby palette. Slider value and
master brightness are preserved.

**Punch amount:** A live 0–100 slider in Frequency → Punch. 50 preserves the
balanced tuning, 100 restores original Punch, and 0 is gentler. Fast attack stays
constant; amount glides between settings. Saved across reboot; brightness stays capped.

**Slider feel:** Larger grab areas, live dragging, fine Shift-drag, focused wheel
control, Escape to undo a drag, and a warm/cool gradient. Writes are coalesced with
one acknowledgement in flight; the engine now checks settings every 100 ms.
Core and UI checks passed (50 unique tests). Live SSH controls reached 0/50/100
with the same engine PID, then restored the original style and brightness.
Network delay still varies; the 100 ms polling interval is not end-to-end latency.

**Punch refinement:** Gentler band emphasis, broader color regions, half the hue
variation, and softer brightness drops (160 ms release). The 25 ms attack,
35/90 ms pixel smoothing, 60 fps target, and master brightness cap stay the same.

**Two strips:** GPIO18 + GPIO13, 100 addressable groups each, one continuous
200-pixel canvas. Shared PWM driver, brightness, and shutdown cleanup. Opt-in
setup backs up system files and reserves PWM by disabling onboard analog audio;
Bluetooth/USB remain available. Reboot required; single-strip PCM stays the default.
Pi core checks passed (42 tests, six optional UI tests skipped). A 10-second live
test addressed each channel separately, exchanged colors, cleared both spans,
and released the controller before restarting the service. Failed initialization
never calls C hardware cleanup on an uninitialized controller.

**Punch:** Flow / Punch buttons in the Frequency pane. Punch adds six vivid hues,
strong musical contrast, 35/90 ms pixel smoothing, and up to 60 fps rendering.
Master brightness still caps output. Quiet feature frames stay dark; Flow remains
available. Band visualization follows the selected style. No additional Pi FFT.

**Checks:** 46 tests across core and optional UI environments on laptop and Pi;
10-second live Punch test saw all six bands and changing RGB output at the existing
40% cap. Clean service shutdown cleared LEDs and released capture resources.

**Wiring:** [Dual-strip setup](docs/second-strip.md), including common grounds,
separate positive rails, and the move from PCM to dual PWM.

**Controls:** Visible Standby / Sound / Auto buttons and Palette / Frequency color
selection. Auto uses ten seconds since last audio; Sound stays dim while silent.
White follows mode brightness and remains steady in Standby.

**Earlier checks:** 41 automated tests across core and optional UI environments; live pane,
mode controls, output preview, and preference restoration with one unchanged LED
PID. Auto correctly stayed reactive with ongoing audio; the 10-second silence
boundary is covered by the state-machine test.

**Visualization:** A dedicated conditional Frequency pane, six color-coded bands,
Hz ranges, smoothed Pi output preview, and 5 Hz telemetry. Palette dropdowns show
color swatches. Standby uses the chosen palette. Old Spectrum scenes migrate safely.


**Feature:** Spectrum scene; six musical frequency bands drive saturated color.
FFT runs on Omarchy, independently of the dashboard, with a small SSH feature feed.

**Resilience:** One packet in flight, expiring receiver challenges, 0.75-second
feature expiry, automatic capture/link retry, and rainbow fallback. Pi loudness
continues to control quiet dimming and standby. Existing scenes remain available.

**Capture fix:** Use the combine sink’s explicit Pulse monitor; direct PipeWire
capture failed to attach to the virtual node on this laptop.

**Timing:** 0.08 ms median laptop FFT benchmark; 42.67 ms windows, up to 20 Hz updates.
The TUI separates FFT cost, SSH RTT, and feature freshness. Sound/light alignment
remains uncalibrated. [Assessment, installation, and rollback →](docs/spectrum.md)

## 1.1.0-dev · TUI branch

**Color & feel:** Sunset, Ocean, Ember, and Candy palettes; eight picker presets;
mouse/keyboard brightness and warm/cool sliders. White stays steady, its midpoint
preserves Workshop, and rapid slider edits are coalesced. CLI: `lights white 0..100`.

**Audio timing:** 48 kHz / 16-bit mono, 21.33 ms analysis window, and a clearly
labeled 20 ms capture request. End-to-end latency remains explicitly unmeasured.

**Dashboard refinement:** Shorter labels, compact controls, btop panel colors and
graph gradient. All controls and statistics remain. Hyprland tiles the app normally
instead of forcing a floating window; narrow tiles stack the panels.

**Omarchy app:** SUPER+SPACE → Sound Lighting; app icon, native terminal window,
active theme colors, local dashboard, bounded SSH reconnects, offline countdown,
and acknowledged controls. Disconnected changes are not queued.

**Mute fix:** AUX, combined output, and the Pi feed now share mute/unmute without
changing volume levels. Silence dims the strip quickly, then standby returns after
four seconds. Workshop and forced Screensaver retain their ambient behavior.

**Fixed:** Status refresh preserves brightness drafts; dashboard exit waits for its
SSH child to be reaped. Launcher installation backs up and validates its window rule.

**Checks:** 31 tests across core and optional UI environments; actual SSH drop and
reconnection with controls restored; real mute → dim (~2s) → standby (~5s), then
unmute → sound reaction, all with one unchanged lighting PID.

**Features:** Live terminal dashboard; scene and screensaver controls; brightness;
separate color dialog with swatch and presets; animated Custom hue; signal history,
capture retries, peak/clipping counters, and Bluetooth route/USB detection.

**Behavior:** Controls update the existing service and persist across reboot.
Closing or canceling the dashboard leaves lighting alone. Textual is optional and
isolated from the LED engine. Narrow terminals scroll through stacked panels.

**Verified on the Pi:** 20 core/backend tests plus 3 optional UI interaction tests;
live Custom color at 70%, screensaver override, and preference restoration without
an engine PID change; real SSH terminal open/exit with lights and recorder still running.

**Limits:** Signal history samples at 1 Hz; audio routes at 5 seconds. Radio packet
loss and AUX/Bluetooth latency remain unmeasured. This branch is not a tagged
stable release. See the [dashboard guide](docs/dashboard.md), including rollback.

## 1.0.0 · 2026-09-07

### Features

- Three scenes: saturated Rainbow, drifting Aurora, and steady warm-white Workshop.
- `lights` CLI: scene, brightness, auto/idle mode, timeout, threshold, and live status.
- Validated settings persist across reboot and apply without restarting the driver.
- Smooth crossfades between scenes and brightness settings.
- Health status includes input availability, RMS, scene, mode, and settings errors.
- Optional laptop service keeps the paired AUX/Bluetooth audio route repaired.
- Upgrade preflight checks, configuration backups, and a documented rollback path.

### Fixes

- Rebuild stale combined audio routes when the Pi's Bluetooth endpoint changes.
- Select the music profile when a paired link returns without its playback sink.
- Invalid live settings keep the last good values; missing/restored settings recover.
- Installer refuses to ignore a failed service stop or overwrite an unrelated command.
- Installer preserves existing scene/brightness preferences.

### Verified for this release

- All 16 automated tests on the Pi, including settings rejection and recorder death/retry.
- Live scene and brightness changes with no lighting-process restart.
- Actual reboot: saved scene restored and laptop audio reconnected automatically.
- Live recorder termination: capture recovered while the same lighting PID stayed up.

### Supported scope

- The documented Pi 4, user `pi` / UID 1000, GBR WS2811 installation and PipeWire laptop.
- No claim of Bluetooth/AUX latency calibration, automatic current limiting, or
  multi-day endurance validation. Other hardware and layouts require adaptation.


## 0.2.0 · 2026-09-07

### Features

- Lights start at boot without a desktop login or connected audio source.
- Saturated idle animation starts immediately; music smoothly takes over.
- Fifteen seconds of quiet returns to idle; sound resumes reaction automatically.
- Dedicated virtual Bluetooth input removes the USB sound-card dependency.
- Versioned service/audio configuration, installer backups, and installation guide.

### Fixes

- Missing or disconnected audio no longer exits the LED program or freezes animation.
- Restart failed/stalled capture with a five-second retry interval.
- Refuse fallback to an unrelated capture device when the intended target is absent.
- Use a music-only Bluetooth receiver role to avoid headset-profile reconnections.
- Stop the recorder directly as the Pi user and preserve orderly service shutdown.

### Known limitations

- Bluetooth/AUX timing remains uncalibrated; the laptop helper may be needed after reboot.
- Installer targets the documented pi/UID 1000/repository layout.
- Very quiet audio may need a lower `--threshold`; persistent noise may need a higher one.
- No software current limiting. Power loss/SIGKILL cannot guarantee clearing.


### Verified

- Six automated tests on the Pi's Python 3.13 runtime.
- Real Bluetooth silence: idle after 15 seconds, sound mode restored automatically.
- Real reboot: service started in idle, recovered audio, and remained active with zero restarts.

## 0.1.0 · 2026-09-07

### Features

- Bluetooth audio from the laptop alongside wired speaker playback.
- Saturated bands with a slow, roughly 70-second color cycle.
- Smoothed music-driven brightness and a steady light floor between songs.
- Ten-second tests or continuous operation with `--seconds 0`.
- Warm white, garage gradients, chase, rainbow, and channel-check demos.
- One maintained live script; earlier experiments archived under `legacy/`.

### Fixes made during development

- Corrected the installed strip's color order to GBR.
- Used GPIO21 PCM to avoid GPIO18's onboard-audio conflict.
- Removed sudden bass-driven hue shifts and restored full saturation.
- Clear LEDs and release the native driver and recorder on normal shutdown.

### Known limitations

- Bluetooth introduces latency; synchronization with AUX is not calibrated.
- Capture uses the USB output monitor, not the microphone. Keep the USB card
  connected, even though it needs no aux cable.
- PipeWire/WirePlumber must run for user `pi`. Unattended boot startup and
  automatic Bluetooth reconnect are not configured.
- Loss of audio frames for three seconds stops the program and clears LEDs.
  Silence containing valid frames continues at the light floor.
- The laptop's combined output is temporary. Recreate it after an audio-server
  restart. The helper moves Chrome; other existing apps may need manual routing.
- Power loss, SIGKILL, or hardware/driver failure can prevent clearing.
- No automatic current limiting or power-supply sizing is provided.

### Verified

- Pi 4, Python 3.13.5, NumPy 2.2.4, rpi_ws281x 5.0.0.
- Live Bluetooth capture, repeated short LED tests, and continuous playback.
- Clean service stop and recorder/driver cleanup.

Earlier versions were experiments rather than releases. Their files and Git
history remain available in the [legacy archive](https://github.com/jbruder236/Sound-Lighting-Project/tree/2aa502b19be243fbbc0acc3baf7cb72df6c51dda/legacy).
