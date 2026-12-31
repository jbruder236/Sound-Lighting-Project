"""Explicit, hardware-free studio simulation with its own persistent settings."""
import colorsys
from dataclasses import asdict
import math
import time

from dashboard_data import Backend, Settings, atomic_json
from colors import white_rgb
from flow import Flow
from sequences import SequenceMotion, sequence_colors


class DemoBackend(Backend):
    demo = True
    host = 'Demo studio'

    def __init__(self, config, readonly=False):
        super().__init__(config=config, readonly=readonly)
        self.config.parent.mkdir(parents=True, exist_ok=True)
        if not self.config.exists():
            atomic_json(self.config, asdict(Settings(scene='aurora', brightness=178)))
        self.started = time.monotonic()
        self.motion = SequenceMotion(self.started)
        self.flow = None
        self.last_frame = self.started

    @property
    def connection_text(self):
        return 'Demo · simulated light and audio'

    def status(self):
        s = self.settings()
        now = time.monotonic()
        t = now - self.started
        bands = [.15 + .7 * (math.sin(t * (.7 + i * .13) + i) * .5 + .5) ** 2 for i in range(6)]
        colors = []
        offset = self.motion.update(now, s.selected_combo,
                                    s.sequence_speed if s.scene == 'sequence' and s.behavior == 'idle' else 0.)
        if s.behavior == 'sound' and s.frequency_style == 'flow':
            # Browser snapshots are slower than the Pi. Advance the same Flow
            # calculation in short steps so both controls behave alike.
            elapsed = min(.25, now - self.last_frame)
            if self.flow is None:
                self.flow = Flow(100)
                # A mode change can share a clock tick with the last idle
                # snapshot. Seed Flow before drawing its first frame.
                elapsed = max(elapsed, 1 / 60)
            steps = max(1, math.ceil(elapsed * 60))
            for _ in range(steps):
                self.flow.update(elapsed / steps, {'bands': bands, 'rms': .04 + bands[0] * .1},
                                 s.threshold, s.flow_motion, s.flow_pulse)
            colors = ['#' + ''.join(f'{round(c):02x}' for c in rgb) for rgb in self.flow.frame()]
        else:
            self.flow = None
        self.last_frame = now
        if s.scene == 'sequence' and s.behavior == 'idle':
            colors = sequence_colors(s.selected_combo, 100, offset=offset)
        for i in range(0 if colors else 100):
            p = i / 99
            if s.behavior == 'sound':
                hue = (p * .75 + t / (20 if s.frequency_style == 'sections' else 50)) % 1
            else:
                center, spread = {'aurora': (.61, .17), 'sunset': (.04, .09),
                                  'ocean': (.51, .09), 'ember': (.04, .04),
                                  'candy': (.88, .12)}.get(s.scene, (.5, .5))
                hue = (center + spread * math.sin(p * math.tau - t / 22)) % 1
            rgb = colorsys.hsv_to_rgb(hue, .9, 1)
            if s.behavior == 'idle' and s.scene == 'custom':
                rgb = tuple(int(s.color[j:j + 2], 16) / 255 for j in (1, 3, 5))
            elif s.behavior == 'idle' and s.scene == 'workshop':
                rgb = tuple(c / 255 for c in white_rgb(s.white))
            # Build all pixels without relying on the hardware/NumPy engine.
            color = '#' + ''.join(f'{round(c * 255):02x}' for c in rgb)
            colors.append(color)
        colors = ['#' + ''.join(f'{round(int(c[j:j + 2], 16) * s.brightness / 255):02x}'
                               for j in (1, 3, 5)) for c in colors]
        sound = s.behavior == 'sound'
        return dict(stale=False, state='running', updated_at=time.time(),
                    control_connected=True, blocks_per_strip=100, strip_count=1,
                    output_gpios=[18], strip_preview=colors, scene=s.scene,
                    behavior=s.behavior, frequency_style=s.frequency_style,
                    flow_motion=s.flow_motion, flow_pulse=s.flow_pulse,
                    sequence_speed=s.sequence_speed, sequence_offset=offset,
                    brightness_percent=round(s.brightness / 255 * 100),
                    effect_active=sound, mode='sound' if sound else 'idle',
                    rms=.04 + bands[0] * .1 if sound else 0,
                    spectrum='receiving' if sound else 'waiting', spectrum_bands=bands if sound else [0] * 6,
                    spectrum_reason='Simulated audio; no microphone or Pi is connected',
                    spectrum_fft_ms=1.2, spectrum_ssh_rtt_ms=8.4, spectrum_age_ms=24,
                    spectrum_delivery_hz=59.8, render_fft_hz=59.7, render_hz=60,
                    analysis_hz=60,
                    spectrum_buffer_ms=34, render_input_age_ms=37.4 if sound else None,
                    reaction_source='spectrum' if sound else None, uptime_seconds=round(t),
                    audio_graph={'peers': ['Simulated source'], 'routed': ['Demo audio'], 'sink': True})
