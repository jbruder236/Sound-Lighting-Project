# The room, at a glance

The `TUI` branch adds a terminal remote to the existing light service. One process
still owns GPIO. Opening a dashboard starts no recorder, changing a control needs
no restart, and closing it leaves the lights on.

![Sound layout with illustrative readings](images/spectrum.png)

## Open it

On this Omarchy laptop, **SUPER+SPACE → Sound Lighting**. It opens in your default
terminal with an app icon and the active Omarchy btop palette, including its colored panel borders and graph gradient. Reopen after
changing themes to pick up the new palette. You can also run:

```sh
sound-lighting
```

The interface runs on the laptop. A single SSH connection streams Pi status and
acknowledges settings changes. It uses your existing `rpi4` SSH configuration and
key; it never stores a password. No extra network port is opened.

When the Pi is missing, the window stays open, reports the connection error and
retry countdown, and retries five seconds after each failed attempt. Connection
attempts are bounded. Controls are disabled while disconnected; changes are not
queued for an unexpected later replay. If an acknowledgement is lost, check the
live settings after reconnecting before retrying. Closing the app closes its SSH
agent; the light service and laptop audio helper keep running.

![Pi offline with automatic retry](images/offline.png)

On the Pi: `sudo lights tui` still works after `bash install/install-tui.sh`.
For observation only on the laptop: `sound-lighting --read-only`.
Use a terminal around **110 columns × 38 rows** for the full view. The music pane sits beside the controls. Narrower windows
stack the panels; scroll or Tab to reach the remaining controls. The app tiles,
resizes, and moves between workspaces normally; it no longer forces a floating size.

| Control | What happens |
| --- | --- |
| Mode / S / R | Standby shows palette/color controls; Sound shows musical effects and stays dim while quiet. |
| Effect / F | Sound offers Flow (F), Warble, Punch, and Sections. The Flow hint shows the motion and pulse percentages set in [Studio](web-studio.md) or via `lights flow-motion` and `lights flow-pulse`. Warble adds gentle center-out ripples. Sections expands narrow song palettes around a slowly adapting 30-second color reference, then blends their movement across all 100 controllable blocks per strip. Its Sample rate slider ranges from 5–60 Hz, default 10 Hz; higher values move the contour faster. Punch exposes its intensity slider beside the effect buttons. |
| Palette | Shown only in Standby, with colored swatches. The choice is retained as the fallback during FFT outages. |
| Palette → Combos | Choose a saved repeating sequence, or open New combo / Edit combo to set its colors, order, and LED blocks per color. |
| Brightness | Master level during Sound playback. Flow can pulse below this level. Set Brightness pulse to 0% in Studio for steady output while music plays. Silence still dims. Drag for live updates; Shift-drag is finer. Arrows change 1%, PgUp/PgDn 10%, Home/End reach the limits. Zero stays dark, including after reboot. |
| Punch · gentle ↔ vivid | Shown beside Effect → Punch. 0 is gentle, 50 is the balanced tuning, 100 is most vivid; fast attack stays constant. |
| White · warm ↔ cool | Choose Palette → White, then drag or use arrow keys to adjust its tint. 0 is warm, 100 cool; 50 preserves the original Workshop white. |
| Color / C | A separate dialog with a hex field, live swatch, and eight presets. Apply selects Custom. Cancel or Escape changes nothing. |
| Q | Close only the dashboard. |

Musical effects open a dedicated live pane with colored band shares and Hz
ranges, a strip preview, and a short explanation of what controls the output.
The preview shows every one of the Pi’s smoothed RGB commands, with display
intensity boosted so colors remain readable at low LED brightness. This affects
only the screen; it is not a measurement of the physical LEDs. Swatches are approximate. Band
telemetry is displayed over SSH at up to 20 Hz from the native 60 Hz analysis feed; the engine samples RGB commands at about 12 Hz in Sound; narrow windows use horizontal
meters. Missing/stale data clears the visualization.

## Custom color combos

In **Standby**, choose **Palette → Combos**, then select a saved combo. Three
starters are included: Rose & ice, Sunset bands, and RGB blocks. **New combo…**
creates another; **Edit combo…** changes the selected combo, including its name.
The library is saved on the Pi with the other settings and survives reopening
the dashboard and rebooting.

![Combo editor with a high-contrast preview of strip 1](images/combos.png)

Set **Number of colors** (1–32), or use + / −. Each row has a hex color, a color
picker button, and its **Block size** (1–2000 consecutive LED groups). Type the
size directly or use the row's **− / +** buttons for one-group adjustments.
**All block sizes → Set all** changes every color's size together; Enter in that
field also applies it. These changes update the draft preview immediately;
**Apply combo** sends the result to the lights. Use ↑ / ↓ to reorder, or ×
to remove a color. Each cell is one addressable group on the real WS2811 strip,
which may contain several physical LED packages wired to the same controller.

For example, red × 3, blue × 2, and black × 1 repeats as three red blocks, two blue
blocks, and one off block. The sequence starts at block 1 on **each** strip and
repeats until its end; an incomplete final repeat is cut short. If a cycle is
longer than the strip, the editor tells you that only its first blocks fit.
The layout is steady in Standby, with the normal fade when applying a change.

The **design preview** updates as you edit, before saving. Large colored cells on
a dark background boost display intensity without changing the saved RGB values
or the lights' brightness. Each cell represents exactly one block; **×** is off. Read left
to right, then continue on the next row. Row labels show the starting block
number. Only **strip 1** is currently installed, with all **100 addressable blocks** shown.
Narrow windows wrap the rows without dropping or combining blocks. Strip size
comes from the Pi; an unavailable size is explicitly labeled as an assumed
100-block strip.

**Apply combo** saves and selects the pattern in Standby; **Cancel / Escape**
leaves the lights and saved combo unchanged. Up to 32 named combos are supported.
Brightness and other preferences are preserved. The main dashboard’s **live
output** preview is available in both Standby and Sound and follows the engine’s
colors and fading, with display intensity boosted for readability. Off blocks
remain visibly marked. It shows commands sent to the LEDs, not measured light.
An older Pi engine must be updated and restarted to provide the full preview.

The music pane also shows **FFT → Pi → lights Hz**, measured from actual events
over the last 10 seconds, plus render fps and the adaptive playback target. Startup
uses the elapsed window. The buffer smooths network bursts; it adds delay and
does not remove the existing color blending. Outages show missing rates.

The custom scene uses the existing slow waves and gentle sound response. It holds
the hue you picked; brightness still varies across the span. White (the `workshop` scene in the CLI) is the constant utility-light option in Standby.
Its slider blends RGB tints, not calibrated Kelvin temperatures. The terminal
swatch is an approximation of the LEDs. `sudo lights white 25` also selects White.
The Pi checks saved settings roughly every 33 ms at normal frame rates. Blackout
bypasses the master fade. Network and control acknowledgement can add delay. The top strip shows what
the engine has actually applied. Remote changes refresh the controls while keeping
an active slider adjustment intact. Slider drags update live, with one acknowledged write in flight and only the newest
values waiting. Release sends the final value; Escape restores the value from before
the drag. Shift-drag gives fine control; wheel changes a focused slider by 2%
(Shift-wheel 1%), while unfocused sliders let the page scroll. Bigger hit areas,
hover/focus highlighting, and a warm/cool track make controls easier to read. CLI changes appear in live status too.

![Palette dropdown preview](images/palettes.png)

![Separate color-picker dialog](images/color-picker.png)

## Read the room

- **Standby / Sound:** Sound dims during silence and never switches to Standby
  on a timer. Standby keeps the ambient palette moving and ignores audio.
- **Signal:** RMS from fresh laptop analysis, falling back to Pi Bluetooth capture
  when the laptop feed expires. The level is shown in dBFS with a 20-second scrolling
  history sampled five times per second. The graph places the rolling arithmetic mean of RMS at half-height; twice
  that mean reaches the top. Startup uses the samples collected so far. Fast transients between status updates may be missed.
- **Bluetooth audio:** source/route, PCM availability, RMS and the sound-history graph.
  Retry and clipping counts appear only when nonzero.
- **Timing:** current and 10-second averages for laptop FFT compute, FFT SSH round
  trip, and Pi FFT data age. Hover over the table for definitions. These are not
  sound-to-light latency measurements.
- **IP connections:** control SSH, engine availability, FFT delivery and Pi receipt.
  Recent fault indicators lead to expandable Diagnostics with raw evidence,
  capture counters, engine/recorder PIDs and uptime. Pi observations become unknown
  when control SSH is unavailable.

An open capture sink can produce silent frames without a connected laptop.
Bluetooth connected, routed audio, and audible signal are separate observations.
End-to-end latency, radio packet loss, and the AUX/Bluetooth timing offset are not
measured. Audio inspection failures appear on the dashboard and retry automatically.

The warm/cool slider appears when **Palette → White** is selected. Sound hides the palette and white controls entirely; the saved palette is retained
for Standby and missing-FFT fallback.
The band display updates at up to 20 Hz over SSH, with bold fractional blocks,
90 ms release, and falling peak marks; the sound history retains its 20-second view.

Charts use btop’s installed CPU gradient for sound history and softer theme hues
for the musical bands. The RMS trace uses two dot columns per terminal cell for fine detail.
Brief UI scheduling gaps are visually interpolated; real silence, disconnection,
and long gaps still clear. Musical meters use 15 ms attack and 90 ms release.

Mode buttons have a three-row hit area. Standby hides the Effect controls while
remembering the chosen sound effect. Brightness uses only the live slider.
Link sits at the bottom, below Sound. The RMS graph is relative to its rolling
20-second mean; numeric RMS and the dBFS meter remain absolute measurements.


## Install the optional interface

First update the Pi’s `TUI` checkout so `tools/remote_agent.py` is present. The
supported Pi user already has noninteractive sudo for the existing lighting setup.
Verify the existing key-based connection with `ssh -o BatchMode=yes rpi4 true`.
Then, on Omarchy, from the laptop checkout:

```sh
python3 tools/install_omarchy.py --host rpi4
```

The installer creates `~/.local/bin/sound-lighting`,
`~/.local/share/applications/org.omarchy.SoundLighting.desktop`, and an SVG icon
under `~/.local/share/icons/hicolor/scalable/apps/`. Dependencies live in
`~/.local/share/sound-lighting/tui-venv`. The launcher references this checkout;
rerun the installer if you move it. Replaced launcher/icon files are backed up
under `~/.local/state/sound-lighting/install-backup/`. An app-specific rule in
`~/.config/hypr/sound_lighting.lua` uses normal Hyprland tiling; the installer
adds its include to `hyprland.lua`, reloads and validates it, and restores the old
configuration if validation fails. Your terminal configuration remains unchanged.

The Pi-hosted interface is also available:

From a clean checkout on the supported Pi layout:

```sh
cd /home/pi/Sound-Lighting-Project
git fetch origin
git switch TUI
git pull --ff-only
sudo bash install/install.sh
bash install/install-tui.sh
sudo lights tui
```

The core install briefly restarts audio and lighting. The optional installer does
not interrupt either. It pins Textual in
`/home/pi/.local/share/sound-lighting/tui-venv`, runs the dashboard tests, and installs
the `lights tui` launcher. The LED service keeps its existing system Python,
NumPy, and WS2811 library. `python3-venv` is required to create the environment.

The local UI consists of `tools/dashboard.py`, `tools/dashboard.tcss`, and
`tools/dashboard_data.py`, plus the small slider, palette-preview, and spectrum-pane widgets. It imports shared settings validation and reads the
engine's status JSON. PipeWire inspection runs as `pi`, even when the dashboard
runs under sudo, and its short-lived subprocess is reaped on timeout or exit.

## Test without touching the strip

```sh
python3 -m unittest discover -s tests
python3 -m unittest discover -s tests -p test_remote.py
~/.local/share/sound-lighting/tui-venv/bin/python -m unittest discover -s tests -p test_dashboard.py
```

The core suite skips optional UI interactions when Textual is absent; the second
command runs those interactions in a headless terminal against temporary settings.
The suite checks preserved preferences, brightness validation, color save/cancel,
read-only behavior, stale status, connection-versus-route detection, custom hue
rendering, and recorder cleanup/retry. Transport tests cover initial failure,
reconnection, acknowledged writes, no offline replay, and child-process cleanup.

## Return to 1.0

The `color`, `white`, `color_source`, `frequency_style`, and `punch` settings and extra scenes are specific to this branch.
Back up your settings and remove these fields before returning to `master`:

```sh
cd /home/pi/Sound-Lighting-Project
sudo cp /etc/sound-lighting.json /etc/sound-lighting.tui-backup.json
sudo env PYTHONPATH=RpiLightStripCodes python3 - <<'PY'
import json
from pathlib import Path
from settings import atomic_json
path = Path('/etc/sound-lighting.json')
settings = json.loads(path.read_text())
settings.pop('color', None)
settings.pop('white', None)
settings.pop('color_source', None)
settings.pop('frequency_style', None)
settings.pop('punch', None)
settings.pop('combos', None)
settings.pop('combo', None)
if settings.get('behavior') == 'sound':
    settings['behavior'] = 'idle'
if settings.get('scene') not in ('rainbow', 'aurora', 'workshop'):
    settings['scene'] = 'rainbow'
atomic_json(path, settings)
PY
sudo systemctl stop addy-bluetooth.service
git switch master
sudo bash install/install.sh
```

The dashboard environment can remain installed for your next visit to `TUI`.

The compact **Timing** panel shows current values and 10-second rolling averages
for FFT compute time, FFT SSH round trip, and Pi FFT data age. **Music · laptop
FFT** identifies the laptop monitor source; **Bluetooth audio · Pi input** shows
the separate Pi PCM path. **IP · SSH connections** prioritizes control, engine,
and FFT delivery health; expand Diagnostics for counters and recent fault
details. Sound-only panels are hidden in Standby. See [timing definitions](spectrum.md#compact-timing-and-source-panels).
