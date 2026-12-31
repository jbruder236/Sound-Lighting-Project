# Color that listens

`feature/spectral-color` builds on `TUI`. Select **Flow**, **Warble**, or **Punch** in the dashboard’s **Effect** row,
with **Sound** enabled, to let musical frequency balance shape the strip’s color.
Choose **Flow** for smooth musical color, **Warble** for gentle ripples, or **Punch** for adjustable contrast.
In Sound mode, master brightness limits the output. Flow can pulse below that
level as the mix changes. Warble, Punch and Sections keep each lit group's peak
channel at the master during playback. All four fade during silence and stay
dark at zero brightness. Standby retains its ambient shading.

## Is it viable?

Yes. An earlier 2,048-sample Hann-windowed FFT benchmark on this XPS measured **0.08 ms
median, 0.15 ms p95** over 2,000 windows. At 20 updates per second, FFT work alone
uses roughly 0.2% of one core. Capture, Python scheduling, and SSH cost extra.
The same benchmark on this Pi 4 measured **0.54 ms median, 0.60 ms p95**
(about 1.1% of one core for FFT work at 20 Hz). Both machines can handle it;
offloading leaves the renderer simpler, but the FFT itself was not a major
latency risk. These are short synthetic compute benchmarks, not endurance tests.

The laptop uses `parec` (from `libpulse` on Omarchy) to capture the
selected garage monitor through PipeWire’s PulseAudio compatibility server at
**48 kHz / 16-bit mono**. Direct `pw-record` capture could not attach to this
virtual combine sink during the live check.
A window covers **42.67 ms**, with **23.44 Hz bin spacing**, and updates arrive at
a native **60 Hz**, using a new window every **800 new samples** (16.67 ms).
The 2,048-sample windows overlap; repeated analysis of unchanged audio is not
used to inflate the update count. Capture requests 5 ms latency and reads
256-sample chunks. Analysis continues independently of network acknowledgements. The [NumPy real FFT](https://numpy.org/doc/stable/reference/generated/numpy.fft.rfft.html)
provides the spectrum; a Hann window reduces leakage between neighboring bins.
Fresh laptop RMS also drives sound/quiet detection and Sections. This capture
is taken before the output device's volume, so speaker volume does not dim the
lights. The Pi's 21.33 ms Bluetooth loudness analysis remains a fallback when
fresh laptop features are unavailable. A fresh silent laptop packet remains
authoritative; old Bluetooth audio cannot override it.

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

**Flow** spreads warmer tones across the strip as bass builds and brings
in cooler ones when higher notes stand out. It follows relative changes in
the mix. A sustained, unchanging signal settles to a steady glow.

| Setting | Minimum | Balanced | Maximum |
| --- | --- | --- | --- |
| Color motion (`flow_motion`) | 0% · slow drift | 50% · smooth sweeps | 100% · fast and expansive |
| Brightness pulse (`flow_pulse`) | 0% · steady | 50% · moderate depth | 100% · deep swells |

Use Studio's **Balanced** button to restore both defaults, or run
`sudo lights flow-motion 50` and `sudo lights flow-pulse 50`. The settings
are independent. Both accept integers from 0 to 100. Loading an older file
retires `flow_speed`, preserving the other settings. The next save writes
the new controls.

**Color.** The [renderer](../RpiLightStripCodes/flow.py) normalizes the
six bands and compares each with its own three-second running average.
Stronger bands claim more of a continuous red-to-magenta gradient. A
quiet high note can stand out in a bass-heavy mix. Turning up motion
increases that emphasis, widens the sweeps and shortens the filters.
Each group eases along the same ordered hue scale, with a speed limit of
15°/s at minimum, 93.75°/s at Balanced and 285°/s at maximum. It starts
responding on the current FFT frame and advances by at most 1/30 second
after a stall. See [timing and replay measurements](latency.md#flow-response).

**Light.** Six independent envelopes compare log RMS and local band
accents against a 1.8-second running level. A kick can lift one end of
the room while a higher note lifts the other. The engine interpolates
between them. The 65 ms attack and 200 ms release are filter time
constants. A separate rate limit bounds the change to 3.34 percentage
points per 60 Hz tick at Balanced. At this setting an audible passage
can use 53–100% of the master. At maximum pulse the range is 6–100%.
A constant recording gain above the detection threshold cancels out.
Flow bypasses the final per-group normalization used by other effects.

**Gaps and transitions.** Short gaps hold the last frame. After 160 ms,
the engine eases the gain toward 8% with a 300 ms time constant. A pause
of at least 1.8 seconds clears the recording reference for the next track.
Sound returns with a 140 ms rise. Switching between Flow and other Sound
effects, including FFT loss and recovery, blends from the last displayed
frame for 450 ms. Blackout still takes effect on the next settings update.

**Warble** uses a fixed 45% Punch base with ripples traveling from the
center to both ends of each strip. Bass slows the ripples and brighter
notes quicken them. Quiet input releases their depth. **Punch** uses the
adjustable amount to emphasize different bands.

At the default **50% Punch**, laptop RMS controls a fast adaptive envelope
(25 ms attack, 160 ms release) used by the color animation. Per-pixel smoothing
uses 25 ms on rising channels and 65 ms on falling channels in Punch and Warble.
After smoothing, each nonblack pixel is normalized to full RGB value, then
silence dimming and the user's master brightness are applied. This prevents
audio amplitude or RGB crossfades from reducing the selected playback level.
These are filter time constants, **not measured end-to-end latency**. Punch renders
at a target 60 fps; the FFT feed supplies 60 new analyses/s with 42.67 ms windows.
No extra FFT runs on the Pi. Timing includes capture, SSH and adaptive playback.

**Punch amount** ranges from **0 (gentle)** through **50 (balanced)** to **100 (most vivid)**. It changes band emphasis, region
width, hue variation, and release (200–120 ms). Low amounts also smooth the frequency bands and
limit color speed separately from brightness: near 0, colors move at about 36°
of hue per second with a 700 ms band filter; near 100, color response is much
faster. Near-neutral mixtures keep their previous hue instead of amplifying tiny
spectrum changes into saturated color jumps. The final absolute brightness
stage removes the envelope's amplitude shading. Silent input still dims normally.
The 25 ms
level attack and 25/65 ms pixel filters stay constant. Warble uses a 100 ms
band filter and a hue limit of about 320°/s at its fixed amount. Zero Punch
gives gentle reactive lighting. Master brightness sets the output level.
Amount changes glide over a
120 ms time constant. The saved integer `punch` defaults to 50 in older configs.

Sliders send coalesced live updates during dragging and persist the final value.
The Pi checks settings on the first render tick after 25 ms, normally about
33 ms. Master brightness has a 120 ms time constant. Blackout bypasses that
fade at the next settings update. Adjusting Punch preserves Flow/Punch selection, operating mode, and brightness.

Quiet feature frames stay dim instead of briefly flashing the standby palette.
Missing/expired features fade back to the selected palette and Pi audio takes
over sound/quiet detection. Switching styles preserves mode, palette, and
brightness. `frequency_style` persists as `flow`, `warble`, `punch`, or `sections`; older settings default
to Flow. Standby remains the selected ambient palette with every effect.

## Two modes, one visible control row

- **Standby:** the selected palette keeps moving; White stays steady.
- **Sound:** reacts to audio and stays in sound mode. Silence dims to the existing
  low glow; it does not automatically return to standby.

**Sound effects: Flow / Warble / Punch / Sections.** Palette, custom color, and white tint
controls appear only in Standby. Sound restores the last musical effect.
Musical effects open the live pane with six colored band shares and Hz ranges,
sampled Pi color commands, and the active effect or quiet state. The LED engine receives **60 FFT frames/s**. Dashboard band telemetry updates
at up to **20 Hz**. The engine publishes a snapshot of its RGB commands
about **12 times/s** in Sound. Studio samples those commands at up to 10 Hz.
It includes smoothing and master brightness; terminal color is approximate and
does not measure the strip. Stale telemetry clears the preview.

The palette picker displays a row of color swatches for every option. Picking
another standby palette keeps the musical effect selected;
choosing a custom color or moving the white slider explicitly selects Palette.

![Frequency pane preview](images/spectrum.png)

## The path

```text
Selected garage output ─┬─ speaker (AUX, HomePod, or Bose)
                        ├─ Bluetooth → Pi loudness fallback
                        └─ monitor → laptop FFT + RMS over SSH
                                             ↓
                                  Pi colors / motion / quiet detection
                                             ↓
                                  master brightness slider → LEDs
```

The FFT runs in a separate laptop user service, independent of the dashboard.
Small feature packets stream over one persistent SSH connection at **60 Hz**.
Capture, FFT analysis, sending, and reading acknowledgements are independent.
The sender keeps at most eight unsent frames and drops any queued frame older
than two audio hops (33.3 ms). Receiver-issued leases expire after 250 ms using only the Pi's
monotonic clock; they permit multiple packets in flight and reject delayed TCP
backlog. Sequence numbers reject duplicates and out-of-order frames. The
transport uses protocol 2; deploy both endpoints together.

The Pi receiver keeps a **16-frame bounded timeline** in the atomic RAM file
`/run/sound-lighting/spectrum.json`. It starts with four frame intervals plus
4 ms of headroom. After 30 packets it estimates jitter from up to 240
arrivals. For each packet the receiver subtracts its frame number times 1/60 s
from its Pi receipt time. The spread from the earliest offset to the 97th
percentile, plus 4 ms, sets a **17–83 ms target**. This works without a shared
clock. The origin moves gradually toward the target to avoid visible jumps.

The engine selects the newest due frame every render tick. Arrivals that miss
their slot can be skipped, and one frame can be held over several ticks.
A discontinuity over 200 ms resets the timeline. Each retained packet carries
its own Pi receipt time so the engine can report the age of the frame actually
used. See [Timing the garage](latency.md) for the measurements and tradeoffs.

Received features expire after 750 ms. Missing capture sends explicit inactive
frames; disconnects, stalled capture and expired data retain the existing
silence/fallback behavior. Capture and SSH failures retry after five seconds.
Shutdown terminates and reaps all subprocesses. No GPIO access, new listening
port or per-frame persistent-settings write occurs in the receiver.

The dashboard shows **FFT → Pi → lights Hz** from rolling 10-second event counts:
actual analyses, Pi frame receipts, and distinct frames consumed by the engine.
It separately shows render fps and the current adaptive buffer target. These rates
are measured in their source processes; dashboard redraws cannot inflate them.
Startup uses the elapsed measurement window. Current and averaged compute/RTT
values remain available below the controls.

Fresh laptop RMS controls dimming in **Sound** mode. Pi audio takes over when
features expire. Standby uses the selected palette. White stays uniform and follows mode brightness like other palettes. Changing scenes
does not stop the optional laptop publisher; disable its service if unwanted.

## Timing is not synchronization

The dashboard reports FFT compute time, recent **SSH request/acknowledgement RTT**,
and age since the Pi received the features. These are not sound-to-light latency.
SSH RTT includes receiver processing. The laptop’s `parec --latency-msec=5` capture request
is not a measurement of the entire route either.

Local features bypass Bluetooth buffering and may precede the Pi’s audio signal.
The analysis window, adaptive playback, network jitter, and color smoothing
all affect the result. We have not calibrated AUX/audio/light alignment.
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
independently of the engine’s RGB status writer. The bars use a fixed expanded scale,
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
| Bluetooth → Pi / Pi audio capture | Peer/route inspection and PCM received by the engine. Bluetooth can work while FFT SSH fails, and vice versa. Route inspection refreshes every five seconds. Engine telemetry updates at about 12 Hz in Sound. |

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

## Sections: sampled color contours

Choose **Sound → Sections**, or run `sudo lights effect sections` while in Sound.
Each tick samples a smoothly changing musical color and inserts it at the input
end. Previous samples advance by one native controllable block. The current reels
have **100 blocks each, six physical LEDs per block**. Both strips repeat the
same sequence; the old ten software sections no longer limit the resolution.
Frequency bands share the target color, weighted by their strength, so a small
change in the strongest band does not take over the whole color. The hue eases
toward that target with a 550 ms time constant. A song-relative color adjustment
then expands narrow palettes around their own recent average. Its center and
spread follow the **smoothed color contour**, using an exponentially weighted
**30-second time constant**; raw FFT jitter does not inflate the learned range.
This is a continuously adapting reference, not track recognition or a fixed
30-second delay. It starts learning immediately and eases in over a few seconds.

Small color differences can expand by up to **3×**, with less expansion for
already varied songs. The extra shift tapers off for large palette changes and
is bounded to about 35°. A steady color stays steady; silence, missing features,
and near-neutral mixtures do not train the reference. Songs retain their own
color center instead of all being mapped onto the same rainbow. Both the base
contour and adjusted output keep the maximum speed of **72°/second**.
Near-neutral mixtures hold the previous hue. Adjacent samples blend along the
short path around the color wheel as they move, and the final RGB smoothing
remains enabled. Saturation and absolute brightness are retained through the
transitions. The smoothing time stays the same at every sample-rate setting.

**Sample rate** ranges from **5–60 Hz**, default **10 Hz**. A sample advances one
block every 200–16.7 ms, with motion blended between ticks; at 10 Hz, it reaches
the last block in 9.9 seconds. Rate changes retain the existing color history
and position between blocks. Silence or missing FFT data holds the last color,
while the shared silence fade dims the strip. Missed render ticks resample the
filtered color trajectory rather than adding black gaps. Startup fills the
strip with its first musical color. The FFT band display remains visible.

The audio-analysis feed now supplies **60 new FFTs/s**, independently of the
Sections sampling rate. At 60 Hz, each color sample can use newly analyzed audio
while retaining the time-based color easing. At lower settings, the same color
contour moves more slowly. Network jitter and missed render deadlines can still
cause held or skipped frames; the live measured rates expose that directly.

Before this upgrade, a 10-second live check measured about 0.20 ms per FFT,
19.7 delivered packets/s at the configured 20 Hz limit, and only 34.5 packets/s
with uncapped send-and-wait acknowledgements. A separate pipelined SSH test
received all 600 packets sent over about 10 seconds, with an 83 ms maximum
arrival gap. That measurement motivated the bounded 100 ms playback buffer.
After deployment, a 20-second check measured **60.005 analyses/s**, **59.99
render frames/s**, and **59.99 distinct FFT frames/s consumed by the lights**, with
no dropped sender frames, lease rejections, reconnects or buffer reanchors.
An inaudible live frequency sweep then produced 402 distinct preview colors,
with 59.89 rendered/consumed frames/s and constant peak output at the selected
75% brightness. The analyzer's original monitor was restored afterward.
These are observations from 2026-11-28, not latency guarantees.

For the song-relative adjustment, a replay of 35 seconds of live musical FFT
features widened the middle 80% of the Sections hue range from **41.5° to 60.1°**
(about **45% wider**). Synthetic narrow palettes expand more, while a steady
tone remains steady and broad palettes receive little or no expansion. This
describes commanded colors, not a measurement of the physical strip's light.
On the Pi, the median Sections update took 0.038 ms versus 0.031 ms previously.
The first live check encountered late transport packets and consumed about
48 fresh FFT frames/s while rendering at 60 fps. After transport recovery, a
20-second check measured **59.96 rendered and distinct consumed frames/s**.
The color adjustment adds no buffering or transport changes.

The rate persists as `sections_hz`. CLI: `sudo lights sections-rate 10`.
Old `color_delta` values are accepted for settings compatibility but do not
affect this effect; the Sample rate slider replaces that control.
