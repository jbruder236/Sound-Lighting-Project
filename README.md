# Sound Lighting

**A garage light with a little life in it.**

Rich color rolls along 32-foot WS2811 strips. Music gently lifts the glow.
The colors take their time. The room stays lit.

Built for a Raspberry Pi 4, with a Python program small enough to understand
and change in one sitting.

```text
                     ┌── AUX, Bose or HomePod ──────► Speaker
Garage output ───────┼── Laptop FFT over SSH ──────► Pi ───► Addressable lights
                     └── Bluetooth ────────────────► Pi loudness fallback
```

[Frequency-driven color](docs/spectrum.md) gives bass, mids, and highs their own
colors. In **Sound → Flow**, bass spreads warm tones and higher notes
bring in blues and violets. **Color motion** controls the speed and reach
of the shifts. **Brightness pulse** controls how much the light swells
beneath your master brightness. Both range from 0 to 100%. Press
**Balanced** to return both to 50% without changing the master.
The Pi keeps rendering at 60 fps.

**Warble** adds ripples, and **Punch** emphasizes beats. **Sections**
samples a smoothly changing musical color at **5–60 Hz** and blends its
movement along each strip's 100 controllable blocks. Its Sample rate slider
defaults to 10 Hz. A roughly 30-second color reference gently expands narrow
song palettes while preserving their dominant color. The laptop computes 60 fresh FFTs/s; an adaptive Pi playback
buffer follows Wi-Fi jitter, and the dashboard measures rates through to the lights. Sound stays dim during
silence; **Standby** uses your selected palette. Palette/color controls appear
only in Standby. A compact timing panel shows current and 10-second average FFT
compute time, FFT SSH round-trip time, and Pi FFT data age.
Adding another span? See the [dual-strip setup](docs/second-strip.md).

## Light it up

### Garage Studio

Look down the aisle, pull up to the workbench, or look back in from the
driveway. Pick **Aisle**, **Bench**, **Bikes**, or **Doorway** in the 3D view.
Drag to orbit, Shift-drag to roll, and press Home to reset that camera.
The strip and its reflections follow the Pi. The garage uses WebGL 2.
The strip preview and controls also work without 3D acceleration.

In **Sound**, choose **Surface** for four seconds of flowing frequency
contours or **Stereo** for six segmented meters with amber peaks. Both show
the measured band percentages underneath. **Signal** shows the
[latency measurements](docs/latency.md) for the light and speaker paths.

One persistent backend keeps every Chrome window in sync and stays running
when they close. The existing light engine and audio services keep their jobs.

```sh
python3 tools/install_web.py --host rpi4
# Open Sound Lighting Studio, or visit http://127.0.0.1:8765
```

[Explore the web studio, demo mode, and architecture →](docs/web-studio.md)

![Sound Lighting Studio with simulated output](docs/images/web-studio.png)

### The terminal dashboard

An Omarchy app for the whole room.
Press **SUPER+SPACE**, search **Sound Lighting**, and open it. Palettes, saved color combos, brightness and warm/cool sliders,
a separate color-picker window, and live sound/connection health follow your Pi.
If it is powered off, the app stays open and retries automatically.

```sh
# Install the app on Omarchy, using your existing SSH alias:
python3 tools/install_omarchy.py --host rpi4
```

Closing the dashboard leaves the lights running. [Dashboard guide →](docs/dashboard.md)

For the Bluetooth speaker, select **Garage-Bose-and-Pi** in the laptop's audio
outputs. This sends the same audio to the Bose Flex SE SoundLink and the Pi;
the lighting analyzer follows this selection automatically. Its persistent
PipeWire configuration is `install/61-garage-bose.conf`, installed in
`~/.config/pipewire/pipewire.conf.d/`. AUX/Pi and HomePod/Pi remain separate
output choices. Both Bluetooth devices must be connected for both branches
to receive audio; returning devices attach automatically.

![Frequency controls on Omarchy](docs/images/spectrum.png)

Want it to run whenever the Pi is powered? [Install boot startup](docs/installation.md).

```sh
sudo bash install/install.sh
```

Fresh installations start in Standby. Select Sound for musical effects; select
Standby for ambient palettes. Your mode is saved across restarts. No desktop login
or USB sound card is needed.

After installation, make changes while the lights keep running:

```sh
lights status
sudo lights scene aurora
sudo lights scene workshop
sudo lights scene rainbow
sudo lights brightness 80
sudo lights flow-motion 50
sudo lights flow-pulse 50
```

**Rainbow** is saturated and flowing. **Aurora** is cyan, blue, and violet in broad
moving curtains. **Workshop** is steady warm-white utility light. Changes fade in
without restarting, and your choices survive reboot.
**Sunset**, **Ocean**, **Ember**, and **Candy** add slow, saturated colorways on
this branch. The White slider tunes Workshop from warm to cool; its midpoint
preserves the original tint. Try `sudo lights white 25`.
**Custom**, on this branch, carries your chosen hue through slow motion and soft
sound response. Choose it in the picker, or run `sudo lights color '#ff2870'`.

For precise repeating patterns, choose **Standby → Palette → Combos**. Select a
saved combo or use **New combo… / Edit combo…** to name it, choose 1–32 colors,
and set the number of consecutive LED blocks for each color. Reorder colors with
the arrows. The editor previews every addressable block before you apply; the
dashboard shows all 100 blocks of the currently installed strip 1. Large cells
and boosted preview colors keep patterns readable at low LED brightness.
Type a block size, use its −/+ buttons, or set every color's size at once.
Patterns repeat from block 1. [Combo editor guide →](docs/dashboard.md#custom-color-combos)

Read the [daily controls and recovery guide](docs/operations.md), or the
[hardware/audio setup](docs/setup.md) for a fresh machine. Always stop the service
before starting a separate manual LED test. Normal shutdown clears the strip;
forced kills and power loss cannot guarantee clearing.

## What it feels like

- **Color that stays colorful.** Fully saturated bands, slowly drifting along the strip.
- **Music without the flicker.** Fast changes in sound soften into a gentle glow.
- **Light between songs.** Sound dims during silence; Standby is one click away.
- **At home on Omarchy.** Launcher icon, your active theme, and automatic Pi reconnection.
- **A cord less.** AUX feeds the speaker while Bluetooth carries the same audio to the Pi.
- **No-fuss controls.** Change scenes, brightness, and sound behavior without a restart.

## Ready for the garage · 1.0.0

The tagged 1.0 release remains in Git history; current development includes the dashboard and musical effects.

| | Notes |
| --- | --- |
| Features | Boot startup, three scenes, live controls, saved settings, readable health status, automatic laptop reconnection. |
| Fixed during tuning | Capture recovery; stale Bluetooth endpoints; invalid live settings; orderly recorder and LED cleanup. |
| Known limitations | Tested Pi 4 layout only. Bluetooth/AUX timing is uncalibrated. Power/current limiting is external; no multi-day endurance claim. |

The standard single strip uses **GPIO18 / physical pin 12**, **GBR** and
**100 addressable groups** (`--outputs pwm --count 100`). An existing
`pwm13` installation can run GPIO13 alone. Check **Signal → Garage hardware**
and the actual cable before changing any output setting.
Group count is not necessarily the number of physical LEDs. Brightness is capped
at 255; the animation varies individual channel levels below that ceiling.

See [version notes](CHANGELOG.md) for the concise release history.

## Small by design

| File | Purpose |
| --- | --- |
| [addy_bluetooth.py](RpiLightStripCodes/addy_bluetooth.py) | The live, sound-reactive lighting program. |
| [flow.py](RpiLightStripCodes/flow.py) | Musical color motion and brightness response. |
| [settings.py](RpiLightStripCodes/settings.py) | Shared validation and atomic settings updates. |
| [lights.py](tools/lights.py) | Scene controls and live health status. |
| [dashboard.py](tools/dashboard.py) · [style](tools/dashboard.tcss) | Optional Textual dashboard and color dialog. |
| [dashboard_data.py](tools/dashboard_data.py) | Settings and audio inspection, with no LED driver. |
| [addy_demo.py](RpiLightStripCodes/addy_demo.py) | Utility light, color checks, and sound-free patterns. |
| [connect_garage_audio.py](tools/connect_garage_audio.py) | Restore or continuously maintain AUX/Bluetooth output. |
| [remote_backend.py](tools/remote_backend.py) · [remote_agent.py](tools/remote_agent.py) | Reconnecting SSH control; no extra server port. |
| [legacy/](legacy/) | Earlier experiments, images, and iterations. Deprecated, preserved, visible. |

Python **3.13.5**, NumPy **2.2.4**, and `rpi_ws281x` **5.0.0** are the verified combination.
The existing `RpiLightStripCodes/` path stays stable for the running service.

Made by James Bruder.
