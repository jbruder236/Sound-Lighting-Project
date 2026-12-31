# Sound Lighting Studio

Explore the garage in 3D, pick a palette or sound effect, and check the live
delivery path between the laptop and the LEDs.

![Studio with explicitly simulated output](images/web-studio.png)

## Open the studio

On the laptop, install the persistent backend and launcher:

```sh
python3 tools/install_web.py --host rpi4
```

Open **Sound Lighting Studio** from the application launcher, run
`sound-lighting-web`, or visit **http://127.0.0.1:8765** in Chrome. The launcher
uses Chrome/Chromium's app window when installed, otherwise the default browser.
Open as many tabs or browser windows as you like: they share one backend and one
SSH connection. Closing every window leaves the backend and the light engine
running. The backend starts automatically with your systemd user session.

The Pi needs the existing `tools/remote_agent.py`, an SSH key/known-host entry,
and the same noninteractive sudo access used by the TUI. No new Pi installation,
LED driver, recorder, or FFT publisher is started by the studio. The existing
audio selection and `sound-lighting-spectrum.service` continue to supply music.

The installer creates a separate Python environment in
`~/.local/share/sound-lighting/web-venv`, a user unit at
`~/.config/systemd/user/sound-lighting-web.service`, a
`~/.local/bin/sound-lighting-web` launcher, and a separate desktop entry/icon.
It backs up replaced installer files under
`~/.local/state/sound-lighting/web-install-backup/`. It references this checkout;
keep the checkout on `master` and rerun the installer if you move it.

```sh
systemctl --user status sound-lighting-web.service
journalctl --user -u sound-lighting-web.service -n 50
systemctl --user restart sound-lighting-web.service
# Disable the optional browser service:
systemctl --user disable --now sound-lighting-web.service
```

This is a user-session service: closing Chrome does not stop it. Persistence
across logout depends on the machine's existing user-manager/linger policy;
the installer does not change that policy. A host reboot starts the studio at
the next user session. The independently installed Pi light engine still has
its own boot startup.

## Update an existing installation

In the laptop checkout used by the service, save any local changes first.
For a clean checkout, run the following commands.

```sh
git fetch origin --prune
git switch master
git pull --ff-only
systemctl --user restart sound-lighting-web.service
```

If Git reports diverging history, inspect local commits before continuing.
Refresh open browser tabs after the restart. Switching from the latest Studio
branch keeps the same settings and hardware configuration. For an older Pi
checkout, see the [engine update guide](operations.md#upgrade-without-losing-your-choices).

## The interface

**Studio** stacks the garage, brightness and mode controls on portrait
monitors. Wider landscape windows put the mode controls beside the preview.
Both previews follow the first output’s commands. Select **Inspect output**
to check individual groups. The preview boosts dim colors for visibility
and clears the LED overlay when telemetry is unavailable.

Master brightness has live dragging, keyboard adjustment, four quick levels,
and Blackout. Sliders coalesce rapid edits into the newest value and wait for
acknowledgement. Escape during adjustment restores the value from the start
of the gesture. Zero brightness is saved and remains dark after restarting.

**Ambient** is the engine's Standby (`idle`) mode, renamed for the browser.
All eight palettes and the first four saved patterns are available directly
in Studio. Library shows every saved pattern.
White exposes its warm/cool RGB tint; a custom color exposes a native color
picker and a hex field. Choosing a palette in the library switches to Ambient.

**Sound** exposes Flow, Warble, Punch, and Sections with illustrated motion
cards and six frequency bands. In **Flow**, adjust the two sliders independently.

| Control | 0% | 50% · Balanced | 100% |
| --- | --- | --- | --- |
| Color motion | Slow drift | Broad sweeps that follow changes in the mix | Fast, wide shifts |
| Brightness pulse | Steady during playback | Accents lift quickly and fade gently | Deep dips between accents |

**Balanced** resets both to 50%. It leaves master brightness, sound mode and
the other effects alone. Try 30% motion with 60% pulse to keep the color
changes relaxed while emphasizing the beat. For more movement with almost
steady light, try 70% motion with 15% pulse. The [renderer](spectrum.md#flow--warble--punch)
continues to dim during silence. The garage and strip previews boost dim
master levels while keeping each group's relative brightness visible.

Both sliders sync across windows and survive a restart. Update the settings
reader and `flow.py` on both hosts together. Saved `flow_speed` values are
retired when loading older files, so both new controls start at Balanced.
Older builds reject files containing `flow_motion` and `flow_pulse`.

Punch has an intensity slider. Sections has a
5–60 Hz sample rate control. Sound dims in silence. It retains the selected
ambient palette for the engine's existing missing-FFT fallback.

Use the switch above the spectrum to choose how you see those bands.
**Surface** draws the last four seconds as a series of curves. The newest
reading is in front. Older curves average over a longer time so the history
flows smoothly. **Stereo** lights six segmented meters and briefly holds
amber peaks above the falling levels. The browser remembers your choice.

Both displays use a square-root scale to make quiet bands visible. The
percentages below them show the original readings. In normal motion, each
meter rises with a 32 ms time constant and falls with a 142 ms time constant.
Stereo holds peaks for 190 ms. These timings start when a reading reaches the
page. They affect the display only. The LED commands go straight to the preview
and the audio and Pi timing are unchanged. With reduced motion enabled, both
styles draw the current values without history or peak hold.

![Stereo meters showing simulated levels and held peaks](images/web-stereo.webp)

**Library** includes all palettes and your saved combos. The pattern
workshop supports 1–32 colors, hex/native pickers, 1–2000 groups per color,
reordering, removal, and setting every block size at once. Every installed
group appears in the draft preview. Editing does not affect the lights until
**Save & apply**; Cancel and Escape leave the saved library unchanged. A stale
draft cannot overwrite a library edited in another studio window.

**Neon ants** is a selectable preset in **Library → Patterns**:
deep purple `#540d6e`, mint `#3bceac`, and pink `#ee4266`, one addressable group
each. **Start marching** saves a reusable copy and starts it at 3 groups/second.
Existing combos and brightness are preserved.

The **Scroll speed** slider in Studio and the pattern workshop ranges from
**0 (Still) to 12 groups/second**, in quarter-group increments. Motion moves
toward the end of the strip in crisp, whole-group steps. Zero pauses at the
current position; changing speed or resuming does not reset the pattern.
The workshop animates the draft before saving (unless reduced motion is enabled).
The speed is shared by ambient color combos and saved with the other settings;
it is not a separate speed per library entry. Older settings default to still.
Live telemetry is sampled more slowly than the LEDs, so fast motion can appear
different in the browser inspector.

Scrolling needs the updated `sequences.py`, `settings.py`, and
`addy_bluetooth.py` on the Pi, followed by a light-service restart. Restart
`sound-lighting-web.service` to reload its settings schema and SSH agent, then
refresh the browser. Keep the existing single-strip startup override. Old clients should be reopened after
updating their checkout. Before downgrading to code without scrolling, remove
the `sequence_speed` field from the saved settings; older validators reject it.

**Signal & health** separates audio analysis, Pi delivery, engine consumption,
and output rendering. It includes six frequency meters, a 20-second absolute
dBFS trace, current and 10-second timing averages, hardware information, and
expandable raw diagnostics. See [Timing the garage](latency.md) for how to
interpret Pi receipt-to-render time, SSH round-trip p95 and the PipeWire
output estimate. Missing measurements show a dash. In Sound, **Pin baseline**
keeps a 10-second timing sample in this tab for a side-by-side comparison
after a network or audio output change.

### Looking around the garage

Start in **Aisle** and look past the stripped bike toward the red sport tourer
at the entrance. Choose **Bench** to see the two screens follow the music.
**Bikes** faces the exposed frame under the window. **Doorway** looks back
into the workshop from the driveway. Each camera orbits its own subject.

| Aisle | Bench |
| --- | --- |
| ![Garage looking toward the driveway](images/garage-aisle.webp) | ![Tool chests, work lights and live meters](images/garage-bench.webp) |
| **Bikes** | **Doorway** |
| ![Exposed motorcycle frame beside the window](images/garage-bikes.webp) | ![Reverse angle from the driveway](images/garage-doorway.webp) |

The scene is a stylized reconstruction. Dimensions, shadows and reflections
are estimates. The LEDs and their reflections disappear in blackout. The
heater, work lamps and light from outside are part of the scenery.

| Action | Pointer or touch | Keyboard with the scene focused |
| --- | --- | --- |
| Select a camera | Camera menu inside the scene | 1–4 |
| Orbit | Drag | Arrow keys |
| Roll | Shift-drag or twist with two fingers | Q / E |
| Zoom | Pinch, use + / − or scroll over the focused scene | + / − |
| Recenter the selected camera | Reset arrow | Home |
| Leave full screen | Exit icon | Escape |

The 3D garage uses WebGL 2. On a 1080 × 1920 portrait screen the scene,
slider controls and spectrum share one view. Full screen adjusts the camera
lens to the taller frame. If WebGL is unavailable, the compact strip,
inspector and controls still work. When the browser restores a lost graphics
context, Studio rebuilds the lighting and resumes the current camera.
Camera movements stay in the browser. They never change an LED command.

After upgrading an earlier Studio, restart `sound-lighting-web.service` and
refresh open windows to load the new asset routes. To upgrade the light path,
see the [deployment notes](latency.md#deployment).

The garage preview follows the first output reported by the Pi. The four
approximate spans start at the bench (15%), cross the beam (49%), follow the
window wall (20%) and drop beside the window (16%). Use **Bench → Window**
to flip the lighting overlay and compact strip together if group 1 is by the window.
The browser remembers this choice locally. The inspector stays in electrical
order, and the preview never changes the wiring or settings. The group count
comes from telemetry, with an explicitly marked fallback of 100. Signal &
health lists all reported output pins.

Layouts adapt to desktop, tablet, and narrow screens. Native controls, visible
focus, labeled inputs, dialog focus containment, Escape, and reduced-motion
preferences support keyboard use. No fonts, assets, or scripts are fetched
from a CDN; the frontend works without internet access once installed.

## Run from the checkout

No Node installation or frontend build step is required. Python 3.11+ and the
optional web requirements are sufficient for the server:

```sh
python3 -m venv .venv-web
.venv-web/bin/pip install -r requirements-web.txt
.venv-web/bin/python tools/web_server.py --host rpi4
```

Use `--read-only` for observation, `--port 8767` for another local port, or
`--repo /path/on/pi` for a different Pi checkout. Only loopback binding is
supported. Multiple browser instances on this laptop share the same URL.
To use another computer, tunnel it over SSH rather than exposing an
unauthenticated control port:

```sh
# On the other computer; replace LAPTOP with its existing SSH alias:
ssh -N -L 8765:127.0.0.1:8765 LAPTOP
# Then open http://127.0.0.1:8765 there.
```

The server checks Host and Origin, refuses cross-origin requests, requires a
JSON-specific write header, limits request sizes, and serves an explicit
asset allowlist. It trusts local users; it is not a multi-user authentication
system or an internet-facing service.

## Explore without hardware

```sh
.venv-web/bin/python tools/web_server.py --demo --port 8766
```

Open **http://127.0.0.1:8766**. A persistent banner labels all light and audio as
simulated. Demo uses its own settings file under
`~/.local/state/sound-lighting/web-demo.json` (or `$XDG_STATE_HOME`), never
connects over SSH, and never touches actual lighting settings. Override its
file with `--demo-state /tmp/studio-demo.json`. Flow uses the same color
renderer as the Pi, driven by simulated band levels. The other effects,
audio source and timing readouts are illustrative.

## How the shared backend works

`tools/web_server.py` owns exactly one existing `RemoteBackend`. It keeps the
connection alive with no browser attached. A read-only WebSocket fan-out
publishes snapshots at 10 Hz, using a one-frame queue per client so slow tabs
cannot accumulate a backlog. Writes use `PATCH /api/settings`, the shared
`Settings.parse` validator, and the existing acknowledged SSH protocol.

Each edit includes the previous values of the fields it changes. Writes are
serialized and compared with the latest cached settings: conflicting edits
from studio windows receive HTTP 409, while independent fields can change
without clobbering each other. Ordinary unrelated CLI/TUI edits are preserved
by the existing Pi backend's read-before-write behavior. This does not add a
cross-process transaction to the Pi agent.

When the browser or SSH connection fails, controls pause and pending client
edits are discarded. Nothing is replayed on reconnect. A lost write
acknowledgement is reported as unconfirmed; inspect refreshed state before
retrying. Instance IDs and monotonic snapshot sequences handle backend
restarts and HTTP/WebSocket response ordering.

The frontend lives in `web/`. Local ES modules use a vendored copy of Three.js
0.180.0 (MIT, see `web/vendor/three.LICENSE`). The two minified modules come
from the npm package’s `build/` directory. No Node process or CDN is needed.
The camera pass records each visible surface. The renderer caches the
fixed light and the separate contributions from the workbench, beam and
window. A three-row texture carries individual LED colors and two
progressively softer averages for reflections. Incoming LED and band
readings can update the scene without recalculating the shadows.

While you move, the renderer uses fewer pixels and simpler shadows. On
accelerated hardware it averages five subpixel samples after the camera
stops to smooth thin edges. Software rendering uses fewer facets during
motion and one full-detail pass at rest. The browser checks for GPU
completion without blocking. With two frames still pending, it waits
until the next animation frame and tries again with the latest camera
position and light data.

The spectrum animates independently between telemetry updates. It pauses
when hidden or in a fullscreen garage. A gap longer than 750 ms starts a
fresh history on the next reading. The frame rate beside the scene refers
to the Pi's light engine. Browser redraws and telemetry arrive at separate
rates.

## Validation

```sh
.venv-web/bin/python -m unittest discover -s tests -p test_web.py -v
# Full existing suite also needs NumPy and requirements-tui.txt:
.venv-web/bin/python -m unittest discover -s tests

# Optional graphics checks with a recent Node.js, no npm install needed
node tests/studio_graphics.mjs

# Optional end-to-end browser checks, entirely against a temporary demo
.venv-web/bin/pip install playwright
.venv-web/bin/python -m playwright install chromium
.venv-web/bin/python tests/browser_web.py
```

Run the complete hardware-free suite on Linux. The recorder, remote agent,
and publisher recovery tests rely on POSIX pipes or Linux process information.

The HTTP/WebSocket tests cover persistence, multi-window synchronization,
conflicting and independent edits, combo-library conflicts, offline/read-only
rejection, malformed settings, body limits, request-origin protections, asset
isolation, and bounded queues. Graphics tests cover meter response, the
history limit, camera clearance, geometry, reflected color and blackout.
Browser checks exercise all cameras, both spectrum modes, simulated GPU
stalls, WebGL loss and recovery, controls without WebGL, Flow control sync and reset,
conflict handling, phone and portrait layouts up to 1080 × 1920,
all-block blackout, closing and reopening views,
and backend restart and reconnection. Browser screenshots are written to
the ignored `test-results/` directory.
