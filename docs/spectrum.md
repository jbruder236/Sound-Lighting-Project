# Color that listens

`feature/spectral-color` builds on `TUI`. Select **Flow**, **Warble**, or **Punch** in the dashboard’s **Effect** row,
with **Sound** enabled, to let musical frequency balance shape the strip’s color.
Choose **Flow** for smooth musical color, **Warble** for gentle ripples, or **Punch** for adjustable contrast.
The master brightness slider caps every effect.

## Is it viable?

Yes. On this XPS, a 2,048-sample Hann-windowed FFT benchmark measured **0.08 ms
median, 0.15 ms p95** over 2,000 windows. At 20 updates per second, FFT work alone
uses roughly 0.2% of one core. Capture, Python scheduling, and SSH cost extra.
The same benchmark on this Pi 4 measured **0.54 ms median, 0.60 ms p95**
(about 1.1% of one core for FFT work at 20 Hz). Both machines can handle it;
offloading leaves the renderer simpler, but the FFT itself was not a major
latency risk. These are short synthetic compute benchmarks, not endurance tests.

The laptop uses `parec` (from `libpulse` on Omarchy) to capture the explicit
`garage_dual.monitor` through PipeWire’s PulseAudio compatibility server at
**48 kHz / 16-bit mono**. Direct `pw-record` capture could not attach to this
virtual combine sink during the live check.
A window covers **42.67 ms**, with **23.44 Hz bin spacing**, and updates arrive at
most every **50 ms**. The [NumPy real FFT](https://numpy.org/doc/stable/reference/generated/numpy.fft.rfft.html)
provides the spectrum; a Hann window reduces leakage between neighboring bins.
These windows are separate from the Pi’s existing 21.33 ms loudness analysis.

Six broad bands represent tonal balance rather than identifying notes or instruments.
Flow, Warble, and Punch use the same color mapping:

| Band | Frequencies | Color |
| --- | --- | --- |
| Bass | 40–160 Hz | Red |
| Body | 160–400 Hz | Gold |
| Mids | 400 Hz–1 kHz | Green |
| Lead | 1–2.5 kHz | Cyan |
| Air | 2.5–6 kHz | Blue |
| Shine | 6–12 kHz | Magenta |

## Flow / Warble / Punch

**Flow uses the Punch engine at a fixed 45%**, independently of the saved Punch
slider value. **Warble** layers a subtle ripple over that same Flow field.
Each physical strip has its own center: waves travel toward both ends, with up
to 18% shading and less than two addressable groups of color displacement. Bass
slows the ripple; brighter notes quicken it. Motion glides rather than retriggering
on every beat, and quiet input releases its depth. **Punch** uses the adjustable amount; Standby and Sound are the two
operating modes. **Punch** maps bass → red, body → gold, mids → green, lead → cyan,
air → blue, and shine → magenta. Strong bands claim colored regions across the
span. Broader overlapping regions and gentler band emphasis reduce abrupt color
takeovers. Reduced hue variation and a softer brightness curve calm the movement
without slowing the attack; there is no timed strobe.

At the default **50% Punch**, laptop RMS controls a fast adaptive envelope
(25 ms attack, 160 ms release), with
stronger contrast from roughly 2.5% to 100% of the master cap. Per-pixel smoothing
uses 35 ms on rising channels and 90 ms on falling channels, in all three effects.
These are filter time constants, **not measured end-to-end latency**. Punch renders
at up to 60 fps; the existing FFT feed remains up to 20 Hz with 42.67 ms windows.
No extra FFT runs on the Pi. Timing still includes capture, SSH, and Bluetooth.

**Punch amount** ranges from **0 (gentle)** through **50 (balanced)** to **100 (most vivid)**. It changes band emphasis, region
width, hue variation, brightness contrast, and release (200–120 ms). Low amounts now also smooth the frequency bands and
limit color speed separately from brightness: near 0, colors move at about 36°
of hue per second with a 700 ms band filter; near 100, color response is much
faster. Near-neutral mixtures keep their previous hue instead of amplifying tiny
spectrum changes into saturated color jumps. Low amounts compress brightness
swings and keep the spatial glow more even. Silent input still dims normally.
The 25 ms
brightness attack and 35/90 ms pixel filters stay constant. Zero is gentle reactive lighting,
not off; master brightness remains the output cap. Amount changes glide over a
120 ms time constant. The saved integer `punch` defaults to 50 in older configs.

Sliders send coalesced live updates during dragging and persist the final value.
The Pi checks settings every 100 ms; SSH and existing brightness fades still add
delay. Adjusting Punch preserves Flow/Punch selection, operating mode, and brightness.

Quiet feature frames remain dark instead of briefly flashing the standby palette.
Missing/expired features fade back to the selected palette; Pi audio still controls
mute dimming. Switching styles preserves mode, palette, and
brightness. `frequency_style` persists as `flow`, `warble`, or `punch`; older settings default
to Flow. Standby remains the selected ambient palette with every effect.

## Two modes, one visible control row

- **Standby:** the selected palette keeps moving; White stays steady.
- **Sound:** reacts to audio and stays in sound mode. Silence dims to the existing
  low glow; it does not automatically return to standby.

**Sound effects: Flow / Warble / Punch.** Palette, custom color, and white tint
controls appear only in Standby. Sound restores the last musical effect.
Musical effects open the live pane with six colored band shares and Hz ranges,
sampled Pi color commands, and the active effect or quiet state. Band features
arrive at up to **20 Hz**; the RGB preview samples the 60 Hz renderer at **5 Hz**.
It includes smoothing and master brightness; terminal color is approximate and
does not measure the strip. Stale telemetry clears the preview.

The palette picker displays a row of color swatches for every option. Picking
another standby palette keeps the musical effect selected;
choosing a custom color or moving the white slider explicitly selects Palette.

![Frequency pane preview](images/spectrum.png)

## The path

```text
                     ┌─ AUX → speaker
Laptop garage_dual ──┼─ Bluetooth → Pi loudness → brightness / quiet / standby
                     └─ monitor → laptop FFT → six band weights over SSH
                                                   ↓
                                          Pi color blend → LEDs
```

The FFT runs in a separate laptop user service, independent of the dashboard.
Only small feature packets cross SSH, up to 20 per second. The Pi receiver writes
a bounded JSON document to `/run/sound-lighting/spectrum.json` (RAM), and the LED
process reads at most 20 times per second. No FFT, GPIO access, new listening
port, or per-frame persistent-settings write occurs in the receiver.

Only one packet is in flight. Each needs a fresh receiver challenge, which expires
after 0.5 seconds; buffered packets arriving after a stall are rejected. Received
features expire after 0.75 seconds using the **Pi’s monotonic clock**, so laptop
clock differences cannot make them appear fresh. Missing capture, SSH loss, or
an absent laptop yields a smooth fallback to the selected palette. The publisher
waits up to 900 ms for an acknowledgement and reuses the next challenge after a
rejection, sampling current audio without reconnecting. Capture failures and SSH
loss retry after five seconds; normal shutdown terminates and reaps both children.

The Pi’s local audio signal controls dimming in **Sound** mode; standby and missing features use
the selected palette. White stays uniform and follows mode brightness like other palettes. Changing scenes
does not stop the optional laptop publisher; disable its service if unwanted.

## Timing is not synchronization

The dashboard reports FFT compute time, recent **SSH request/acknowledgement RTT**,
and age since the Pi received the features. These are not sound-to-light latency.
SSH RTT includes receiver processing. The laptop’s `parec --latency-msec=20` capture request
is not a measurement of the entire route either.

Local features bypass Bluetooth buffering and may precede the Pi’s audio signal.
The analysis window, 20 Hz cadence, network jitter, and deliberately slow visual
smoothing all affect the result. We have not calibrated AUX/audio/light alignment.
Offloading avoids adding FFT work to the LED loop, but cannot guarantee lower
end-to-end latency. A future synchronized test could inform an optional color delay.

## Install and try it

First update the Pi checkout to `feature/spectral-color`. Deploy the new engine
and receiver together, then restart the single driver once:

```sh
cd /home/pi/Sound-Lighting-Project
git fetch origin
git switch feature/spectral-color
git pull --ff-only
sudo systemctl restart addy-bluetooth.service
```

On the laptop, from the matching checkout:

```sh
bash install/install-spectrum.sh
systemctl --user status sound-lighting-spectrum.service
```

This installs NumPy into `~/.local/share/sound-lighting/spectrum-venv`; the Pi keeps
its existing Python and dependencies. Endpoints live in
`~/.config/sound-lighting/spectrum.env` (default `rpi4`, the existing Pi checkout,
and `garage_dual`). Existing endpoint customizations survive reinstallation.
The enabled user unit starts with the laptop session and reconnects when the Pi
returns. It does not select a scene or alter laptop routing/volume/mute.

Reopen **SUPER+SPACE → Sound Lighting**, select **Warble**, and choose **Sound**.
Alternatively, on the Pi:

```sh
sudo lights effect warble
sudo lights mode sound
```

Play music. The music pane shows the band balance, a strip preview, local FFT duration,
SSH RTT, and feature freshness. If the feed is unavailable it explicitly shows fallback.
For logs: `journalctl --user -u sound-lighting-spectrum.service -n 30`.

## Return to TUI

```sh
# Laptop
systemctl --user disable --now sound-lighting-spectrum.service
# Pi: migrate settings before returning to the older TUI code.
cd /home/pi/Sound-Lighting-Project
sudo cp /etc/sound-lighting.json /etc/sound-lighting.frequency-backup.json
sudo env PYTHONPATH=RpiLightStripCodes python3 - <<'PY'
import json
from pathlib import Path
from settings import atomic_json
p = Path('/etc/sound-lighting.json')
settings = json.loads(p.read_text())
settings.pop('color_source', None)
settings.pop('frequency_style', None)
settings.pop('punch', None)
if settings.get('behavior') == 'sound':
    settings['behavior'] = 'idle'
if settings.get('scene') == 'spectrum':
    settings['scene'] = 'rainbow'
atomic_json(p, settings)
PY
git switch TUI
sudo systemctl restart addy-bluetooth.service
# Laptop checkout, then reopen the app:
git switch TUI
```

This branch adds `color_source`, `frequency_style`, `punch`, and the `sound` behavior. Legacy `scene: spectrum`
settings migrate to a Rainbow standby palette with Frequency enabled.
The expired feature file is harmless on TUI. The optional environment may remain.

## Live check on this setup

A 12-second sequence of 90 Hz, 700 Hz, and 4 kHz tones arrived as Bass, Mids,
and Air. Observed FFT compute time was 0.15–0.23 ms; sampled SSH RTT ranged
from 5.7–110.8 ms. Stopping the publisher expired the feature feed; restarting
it recovered, with the same LED process. The prior scene/mode was restored.
These are short-run observations, not a latency guarantee.

## Check it without hardware

```sh
# Environment with NumPy (Pi system Python or the laptop spectrum venv)
python -m unittest discover -s tests -p test_spectrum.py
```

Known tones and mixtures verify band mapping, volume/DC invariance, and silence.
Tests also cover bad packets, clock/TTL handling, warm/cool output, idle fallback,
expired network challenges, capture recovery, and child-process cleanup.

## Live musical display

The music pane sits beside the controls in a wide terminal and above the sound
history in a narrow one. It reads fresh FFT features over SSH at up to **20 Hz**,
independently of the engine’s 5 Hz status writer. No additional FFT or faster
status-file writes are needed on the Pi. The bars use a fixed expanded scale,
15 ms attack, 90 ms release, bold fractional blocks, theme gradients, and falling
peak marks. Percentages remain measured band shares; display smoothing never
changes the LEDs. Stale input clears the bars and peak marks.

## Identify a failure in the dashboard

The FFT feed and Bluetooth audio are separate paths. The Music panel names the
current FFT fault; Link shows the evidence for each stage and the last faults
with timestamps. A recovered connection does not erase the last fault.

| Link row | Meaning / next check |
| --- | --- |
| Laptop publisher | A local heartbeat, independent of SSH. Missing or older than two seconds: start/restart `sound-lighting-spectrum.service` and inspect its journal. It also detects a publisher configured for a different Pi. |
| Laptop audio | PCM from `garage_dual.monitor`. Missing/stalled capture identifies the laptop/PipeWire stage; the capture process error is retained. Captured silence is not a broken connection. |
| Laptop FFT | Last analysis time and compute duration. Analysis waits for audio and an available receiver connection. |
| FFT → Pi over SSH | Receiver startup, send, acknowledgement, delayed-packet rejection, or retry. SSH/receiver stderr is retained, including authentication, missing files, and sudo errors. An acknowledgement timeout cannot alone distinguish IP delay from a stalled Pi receiver. |
| Pi FFT receipt | Missing file, invalid/unreadable data, expired packet, waiting laptop capture, silence, or fresh features. The 750 ms expiry stays enforced. |
| Dashboard SSH | A separate connection for controls and return telemetry. If it stops, Pi receipt and Bluetooth state become unknown; cached FFT age continues to increase instead of freezing. |
| Bluetooth → Pi / Pi audio capture | Peer/route inspection and PCM received by the engine. Bluetooth can work while FFT SSH fails, and vice versa. Route inspection refreshes every five seconds; engine telemetry updates at 5 Hz. |

The publisher writes its bounded heartbeat at 5 Hz to
`$XDG_RUNTIME_DIR/sound-lighting/publisher.json` (normally
`/run/user/1000/sound-lighting/publisher.json`). It keeps five recent fault events;
the dashboard shows the latest two plus the last dashboard SSH failure. Counts
and publisher history reset when the publisher restarts; its journal retains
logged faults. These are sampled observations, not a guarantee that every
sub-sample hardware interruption can be identified.

After updating laptop code, restart `sound-lighting-spectrum.service` and reopen
the dashboard. Merging or pulling Git changes does not reload a running Python
process. Update the Pi's `tools/remote_agent.py` and
`RpiLightStripCodes/spectrum.py` together for detailed receipt reasons; old Pi
versions retain a generic missing/expired indication.

### Diagnostic observation · 2026-09-11

The laptop publisher had remained running since September 7 and had not loaded
the merged recovery fix. Restarting it ended the rapid reconnect loop. A later
30-second sample still observed an FFT acknowledgement timeout while laptop PCM,
Pi Bluetooth routing/capture, and dashboard SSH remained available. The updated
TUI identified that transport failure and retained it after recovery.

An additional 150-ping sample with Pi Wi-Fi power saving temporarily disabled
lost four packets (2.7%) and measured 2–347 ms RTT. The simultaneous FFT sample
had 299/300 healthy observations, one delayed acknowledgement observation, and
no new reconnect. This demonstrates variable IP delivery, but does not isolate
RF interference, the access point, or the Pi's wireless driver. Power saving
was restored to its original enabled state; no permanent network tuning was made.

## Compact timing and source panels

Standby shows palette/color, brightness, and control-connection health. Sound
shows Flow/Warble/Punch, brightness, laptop FFT bands, Pi Bluetooth PCM, timing,
and IP/SSH health. Raw counters and fault details are expandable in Diagnostics.
The duplicate dB meter, recurring capture-format/timing prose, and unused USB
rows are removed.

Timing lists **Now** and **10s avg**, in milliseconds:

- **FFT compute:** laptop analysis duration.
- **FFT SSH round trip:** FFT send to Pi receiver acknowledgement, including receiver processing.
- **Pi FFT data age:** the Pi-reported time since its latest FFT receipt, plus time cached by the dashboard. Transit of the telemetry itself is not clock-calibrated. This is freshness, not end-to-end audio/light latency.

The rolling arithmetic averages use observed samples from the preceding ten
seconds; warm-up uses only available observations. Repeated redraws do not
re-count FFT/RTT samples. Missing samples show a dash, not zero. Recent averages
remain visible during a short outage and expire after ten seconds. Switching
modes resets the timing window.

Auto mode, its CLI command/shortcut, quiet timeout setting, and timed transitions
have been removed. Reading an older saved configuration maps Auto to Sound and
discards the timeout; the next save writes only current fields. There is no Auto
mode in the running engine.
