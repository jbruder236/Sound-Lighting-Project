# Sound Lighting

Garage Studio controls 100 addressable groups on a WS2811 strip driven by a
Raspberry Pi 4. The browser shows the garage in 3D, previews each group, and
keeps controls in sync across windows. The Pi keeps rendering when you close
the app.

![Garage Studio with simulated output](docs/images/web-studio.png)

## Try it without hardware

The demo uses simulated readings and a separate settings file. From the repo
root with Python 3.11 or newer, run these commands on Linux or macOS.

```sh
python3 -m venv .venv-web
.venv-web/bin/pip install -r requirements-web.txt
.venv-web/bin/python tools/web_server.py --demo --port 8766
```

On Windows, use PowerShell.

```powershell
python -m venv .venv-web
.\.venv-web\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv-web\Scripts\python.exe tools/web_server.py --demo --port 8766
```

Open [the demo](http://127.0.0.1:8766). Drag to orbit the garage or choose
**Aisle**, **Bench**, **Bikes**, or **Doorway**. The 3D view requires WebGL 2.
The controls and strip preview work without it.

- **Standby** displays a palette or repeating pattern. Try **Library → Patterns → Neon ants** for a scrolling pattern.
- **Sound** follows the music with Flow, Warble, Punch, or Sections. In Flow, **Balanced** resets Color motion and Brightness pulse to 50% and keeps your master brightness.
- **Signal** shows the audio source, FFT delivery, timing, and Pi output.

## Connect the garage

Use `master` on the laptop and Pi. A fresh installation starts in Standby.
The Pi saves the selected mode and brightness across restarts.

1. **Pi** — Check [hardware and audio setup](docs/setup.md) and the [boot service](docs/installation.md). Match the output to the physical data wire. The base service defaults to GPIO21. The [single-strip PWM override](docs/second-strip.md) uses GPIO18 and 100 groups. Keep an existing GPIO13 installation on `pwm13` if wired that way.
2. **Linux laptop** — Configure [SSH access](docs/dashboard.md) and [the spectrum publisher](docs/spectrum.md). The laptop sends frequency data to the Pi over SSH. Bluetooth capture on the Pi provides a loudness fallback.
3. **Studio** — From the laptop checkout, run the installer below with your Pi's SSH alias. It installs a persistent user service and launcher. Keep the checkout in place.

```sh
python3 tools/install_web.py --host rpi4
```

Open **Sound Lighting Studio** or [the local app](http://127.0.0.1:8765).
If you already installed the app from the Studio branch, follow the
[checkout update instructions](docs/web-studio.md#update-an-existing-installation).

## Guides

| Task | Guide |
| --- | --- |
| Adjust lighting, inspect LEDs, or edit patterns | [Garage Studio](docs/web-studio.md) |
| Use the terminal dashboard or CLI | [Dashboard](docs/dashboard.md) · [Daily controls and recovery](docs/operations.md) |
| Route audio or investigate lag | [Audio setup](docs/setup.md) · [HomePod](docs/homepod.md) · [Latency](docs/latency.md) |
| Change wiring or add a second strip | [Output options](docs/second-strip.md) |
| Run the Python, graphics, and browser tests | [Validation](docs/web-studio.md#validation) |

## Code

The [Pi engine](RpiLightStripCodes/addy_bluetooth.py) owns the LEDs.
The [publisher](tools/stream_spectrum.py) analyzes laptop audio at 60 Hz.
The [web server](tools/web_server.py) serves the [frontend](web/) and
shares one [SSH connection](tools/remote_backend.py) across windows.
The [terminal dashboard](tools/dashboard.py) uses the same settings.

See the [changelog](CHANGELOG.md) for release history. The original experiments
are available in [Git history](https://github.com/jbruder236/Sound-Lighting-Project/tree/2aa502b19be243fbbc0acc3baf7cb72df6c51dda/legacy).
The [portfolio](https://github.com/jbruder236/Portfolio-Website) lives in its own repository.

Made by James Bruder.
