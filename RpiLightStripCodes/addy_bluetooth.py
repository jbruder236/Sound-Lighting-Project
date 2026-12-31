#!/usr/bin/env python3
"""Always-on WS2811 lighting: smooth sound reaction or a colorful idle animation."""
import argparse
import colorsys
import math
import os
import selectors
import signal
import subprocess
import time

from pathlib import Path

import numpy as np
from settings import VERSION, SCENES, Settings, SettingsWatcher, atomic_json, read_settings

from spectrum import SpectrumReader, HUES
from colors import white_rgb
from sequences import DEFAULT_COMBOS, SequenceMotion, sequence_pixels
from flow import Flow
from punch import Punch, smooth_pixels
from warble import Warble
from sections import Sections
from stream_metrics import Rate

TARGET = 'lighting_audio'
RATE, CHUNK = 48000, 1024
CAPTURE_LATENCY_MS = 20
PALETTES = {'sunset': (0.98, 0.10), 'ocean': (0.51, 0.10),
            'ember': (0.04, 0.04), 'candy': (0.86, 0.10)}
OUTPUT_GPIOS = {'pcm': (21,), 'pwm': (18,), 'pwm13': (13,), 'dual-pwm': (18, 13)}


def output_strip(output, count, brightness):
    """Keep strip 1 on GPIO18 when the second PWM strip is removed."""
    from rpi_ws281x import PixelStrip, ws
    if output in ('pwm', 'pwm13', 'dual-pwm') and Path('/sys/module/snd_bcm2835').exists():
        raise RuntimeError('PWM requires onboard analog audio disabled; reboot after configuring it')
    if output == 'dual-pwm':
        from dual_pwm import DualPWMStrip
        return DualPWMStrip(count, brightness)
    return PixelStrip(count, OUTPUT_GPIOS[output][0], 800000, 10, False,
                     brightness, 1 if output == 'pwm13' else 0, ws.WS2811_STRIP_GBR)


class LightState:
    """Use actual sound, not merely an open audio device, to select the mode."""
    def __init__(self, now, threshold=0.003):
        self.threshold = threshold
        self.last_update = now
        self.reference = 0.08
        self.envelope = self.mix = 0.0
        self.mode = 'idle'
        self.gain = 1.0
        self.last_sound = -math.inf

    def update(self, now, rms, behavior='sound', fast=False, flow=False):
        dt = max(0.0, min(0.25, now - self.last_update))
        self.last_update = now
        self.mode = 'idle' if behavior == 'idle' else 'sound' if rms >= self.threshold else 'quiet'
        self.reference = max(0.025, rms, self.reference * math.exp(-dt / 6))
        level = min(1.0, rms / self.reference) if rms >= self.threshold else 0.0
        tau = 0.45 if level > self.envelope else 1.6
        self.envelope += (level - self.envelope) * (1 - math.exp(-dt / tau))
        gain = 0.08 if self.mode == 'quiet' else 1.0
        gain_tau = 0.22 if gain < self.gain else 1.0
        if self.mode == 'sound':
            self.last_sound = now
        if flow:
            # Don't blink between notes or ramp up on a single noisy frame.
            if self.mode == 'quiet' and now - self.last_sound < .16:
                gain = self.gain
            gain_tau = .30 if gain < self.gain else .14
        elif fast:
            gain_tau = .1 if gain < self.gain else .06
        self.gain += (gain - self.gain) * (1 - math.exp(-dt / gain_tau))
        target = float(self.mode == 'sound')
        self.mix += (target - self.mix) * (1 - math.exp(-dt / 1.2))


def master_brightness(current, target, dt):
    """Blackout takes effect on the next update. Other adjustments ease in."""
    if target == 0:
        return 0.
    return current + (target - current) * (1 - math.exp(-dt / .12))


def frame(count, elapsed, state, scene='rainbow', color='#ff9646', white=50, spectrum=None,
          combo=DEFAULT_COMBOS[0], blocks_per_strip=None, sequence_offset=0):
    """Keep the approved saturated palette; crossfade only motion and glow."""
    if scene == 'sequence':
        blocks = blocks_per_strip or count
        return sequence_pixels(combo, blocks, math.ceil(count / blocks), state.gain, sequence_offset)[:count]
    if scene == 'workshop':
        level = (1 - .28 * (1 - state.envelope) * state.mix) * state.gain
        return [tuple(round(c * level) for c in white_rgb(white))] * count
    pixels = []
    spectral = (scene == 'spectrum' and spectrum and spectrum['rms'] >= state.threshold and
                max(spectrum['bands']) > 0 and state.mode == 'sound')
    palette = [colorsys.hsv_to_rgb(h, 1, 1) for h in HUES] if spectral else None
    for i in range(count):
        position = i / max(1, count - 1)
        hue = (position * 0.95 - elapsed / 70 +
               0.035 * math.sin(position * math.tau * 2 - elapsed / 9)) % 1
        if scene == 'aurora':
            hue = (0.61 + 0.17 * math.sin(position * math.tau - elapsed / 22)
                   + 0.04 * math.sin(position * math.tau * 2 + elapsed / 17)) % 1
        elif scene in PALETTES:
            center, spread = PALETTES[scene]
            hue = (center + spread * math.sin(position * math.tau - elapsed / 22)) % 1
        ribbon = 0.5 + 0.5 * math.cos(position * math.tau * 2 - elapsed / 4)
        sound_value = (0.72 + 0.28 * state.envelope) * (0.78 + 0.22 * ribbon)
        idle_wave = 0.5 + 0.5 * math.sin(position * math.tau - elapsed / 7)
        idle_value = 0.76 + 0.18 * idle_wave
        value = (idle_value * (1 - state.mix) + sound_value * state.mix) * state.gain
        if scene == 'spectrum' and spectral:
            weights = [energy * (.08 + math.exp(-((position - j / 5) / .3) ** 2))
                       for j, energy in enumerate(spectrum['bands'])]
            mixed = [sum(w * rgb[c] for w, rgb in zip(weights, palette)) for c in range(3)]
            h, saturation, _ = colorsys.rgb_to_hsv(*mixed)
            rgb = colorsys.hsv_to_rgb(h, max(.85, saturation), value)
        elif scene == 'custom':
            rgb = tuple(int(color[j:j + 2], 16) / 255 * value for j in (1, 3, 5))
        else:
            rgb = colorsys.hsv_to_rgb(hue, 1.0, value)
        pixels.append(tuple(round(c * 255) for c in rgb))
    return pixels


def output_preview(pixels, brightness):
    """Every smoothed RGB command after master brightness, not LED measurements."""
    if pixels is None or len(pixels) == 0:
        return []
    return ['#' + ''.join(f'{round(round(c) * round(brightness) / 255):02x}' for c in pixels[i])
            for i in range(len(pixels))]


def reaction_rms(bluetooth_rms, features):
    """Prefer fresh laptop analysis, before speaker volume, including silence."""
    return features['rms'] if features is not None else bluetooth_rms


def absolute_sound_pixels(pixels, gain):
    """Keep musical hues at the master light level, with only silence dimming."""
    pixels = np.asarray(pixels, dtype=float)
    peaks = pixels.max(axis=1, keepdims=True)
    colors = np.divide(pixels, peaks, out=np.zeros_like(pixels), where=peaks > 0)
    return colors * (255 * gain)


class AudioReader:
    """Recover from missing devices/server restarts without blocking animation."""
    def __init__(self, target, user):
        self.command = ['pw-record', '--target', target,
                        '--properties=stream.capture.sink=true node.dont-fallback=true',
                        f'--latency={CAPTURE_LATENCY_MS}ms',
                        '--rate', str(RATE), '--channels', '1', '--format', 's16', '--raw', '-']
        self.options = {}
        if os.geteuid() == 0:
            import pwd
            account = pwd.getpwnam(user)
            env = os.environ.copy()
            env['XDG_RUNTIME_DIR'] = f'/run/user/{account.pw_uid}'
            self.options = dict(user=account.pw_uid, group=account.pw_gid,
                                extra_groups=os.getgrouplist(user, account.pw_gid), env=env)
        self.process = None
        self.selector = selectors.DefaultSelector()
        self.data = bytearray()
        self.next_retry = self.last_frame = self.rms = self.peak = 0.0
        self.blocks = 0
        self.attempts = self.clipped_blocks = 0
        self.last_sample = None

    def disconnect(self):
        if self.process is not None:
            process, self.process = self.process, None
            self.selector.unregister(process.stdout)
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            process.stdout.close()
        self.data.clear()
        self.rms = 0.0

    def poll(self, now):
        if self.process is None:
            if now < self.next_retry:
                return 0.0
            self.next_retry = now + 5
            self.attempts += 1
            try:
                self.process = subprocess.Popen(self.command, stdout=subprocess.PIPE,
                                                stderr=subprocess.DEVNULL,
                                                start_new_session=True, **self.options)
            except OSError as error:
                print(f'Audio unavailable ({error}); idle lights continue. Retry in 5s.', flush=True)
                return 0.0
            os.set_blocking(self.process.stdout.fileno(), False)
            self.selector.register(self.process.stdout, selectors.EVENT_READ)
            self.last_frame = now
        if self.process.poll() is not None:
            self.disconnect()
            self.next_retry = now + 5
            print('Audio recorder ended; idle fallback available. Retry in 5s.', flush=True)
            return 0.0
        # Bound work per render tick and keep only the latest block to avoid lag.
        for _ in range(4):
            if not self.selector.select(0):
                break
            try:
                incoming = os.read(self.process.stdout.fileno(), 65536)
            except BlockingIOError:
                break
            if not incoming:
                self.disconnect()
                self.next_retry = now + 5
                return 0.0
            self.data.extend(incoming)
        complete = len(self.data) // (CHUNK * 2)
        if complete:
            offset = (complete - 1) * CHUNK * 2
            samples = np.frombuffer(bytes(self.data[offset:offset + CHUNK * 2]), dtype='<i2').astype(float) / 32768
            del self.data[:complete * CHUNK * 2]
            self.rms = float(np.sqrt(np.mean(samples * samples)))
            self.peak = max(self.peak, float(np.max(np.abs(samples))))
            self.clipped_blocks += int(np.max(np.abs(samples)) >= 0.999)
            self.blocks += 1
            self.last_frame = now
            self.last_sample = now
        if now - self.last_frame > 3:
            self.disconnect()
            self.next_retry = now + 5
            print('No audio frames; animation continues. Retrying capture in 5s.', flush=True)
            return 0.0
        # Never keep stale loudness after disconnect or a stalled stream.
        return self.rms if now - self.last_frame < 0.2 else 0.0

    def close(self):
        try:
            self.disconnect()
        finally:
            self.selector.close()

    def status(self, now):
        age = None if self.last_sample is None else max(0, now - self.last_sample)
        return {
            'audio': 'receiving' if self.process is not None and age is not None and age < 0.3 else 'waiting',
            'audio_blocks': self.blocks, 'capture_retries': max(0, self.attempts - 1),
            'peak': round(self.peak, 5), 'clipped_blocks': self.clipped_blocks,
            'audio_age_seconds': None if age is None else round(age, 2),
            'recorder_pid': self.process.pid if self.process is not None else None,
            'sample_rate': RATE,
            'sample_bits': 16, 'channels': 1,
            'analysis_window_ms': round(CHUNK / RATE * 1000, 2),
            'capture_requested_ms': CAPTURE_LATENCY_MS,
            'end_to_end_latency_ms': None,
        }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--version', action='version', version=VERSION)
    ap.add_argument('--config', help='Validated settings JSON; hot-reloaded')
    ap.add_argument('--status-file', help='Write live health and sampled LED commands here')
    ap.add_argument('--scene', choices=SCENES, default='rainbow')
    ap.add_argument('--seconds', type=float, default=10, help='0 means continuous')
    ap.add_argument('--count', type=int, default=100, help='Addressable groups per strip')
    ap.add_argument('--outputs', choices=tuple(OUTPUT_GPIOS), default='pcm',
                    help='pcm: GPIO21; pwm: strip 1 on GPIO18; pwm13: GPIO13 only; dual-pwm: GPIO18 + GPIO13')
    ap.add_argument('--brightness', type=int, default=255)
    ap.add_argument('--target', default=TARGET, help='PipeWire sink monitor to capture')
    ap.add_argument('--audio-user', default='pi', help='User owning the PipeWire session')
    ap.add_argument('--mode', choices=('standby', 'sound'), default='standby')
    ap.add_argument('--threshold', type=float, default=0.003, help='Sound threshold as normalized RMS (0..1)')
    ap.add_argument('--audio-only', action='store_true', help='Test audio and mode transitions without GPIO')
    args = ap.parse_args()
    if not math.isfinite(args.seconds) or args.seconds < 0:
        ap.error('Duration must be finite and nonnegative')
    if not math.isfinite(args.threshold) or not 0 < args.threshold <= 1:
        ap.error('Threshold must be greater than 0 and at most 1')
    if not 1 <= args.count <= 2000 or not 0 <= args.brightness <= 255:
        ap.error('Count must be 1..2000 and brightness 0..255')
    if not args.audio_only and os.geteuid() != 0:
        ap.error('Use sudo for GPIO output')
    output_gpios = OUTPUT_GPIOS[args.outputs]
    pixel_count = args.count * len(output_gpios)
    try:
        initial = read_settings(args.config) if args.config else Settings.parse({
            'scene': args.scene, 'brightness': args.brightness,
            'behavior': 'idle' if args.mode == 'standby' else 'sound', 'threshold': args.threshold})
    except (OSError, ValueError) as error:
        ap.error(str(error))
    watcher = SettingsWatcher(args.config, initial)
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    reader = AudioReader(args.target, args.audio_user)
    spectrum_reader = SpectrumReader()
    strip = None
    initialized = False
    max_rms = 0.0
    try:
        if not args.audio_only:
            from rpi_ws281x import Color
            strip = output_strip(args.outputs, args.count, initial.brightness)
            strip.begin()
            initialized = True
        start = time.monotonic()
        state = LightState(start, initial.threshold)
        if initial.behavior == 'sound' and initial.frequency_style == 'flow':
            state.gain = .08
        flow = None
        transition = None
        punch = Punch(start)
        warble = Warble()
        sections = Sections(start, args.count, initial.sections_hz)
        sequence_motion = SequenceMotion(start)
        config = initial
        next_settings = next_status = start
        last_render = start
        next_render = start
        render_rate = Rate(start)
        brightness = float(initial.brightness)
        previous_pixels = None
        display_pixels = None
        last_status_error = None
        print(f'Mode: {initial.behavior}. Standby and Sound are selected explicitly.', flush=True)
        while not stopping:
            now = time.monotonic()
            if args.seconds and now - start >= args.seconds:
                break
            dt = min(0.25, max(0.001, now - last_render))
            last_render = now
            render_rate.tick(now)
            if now >= next_settings:
                config = watcher.reload()
                state.threshold = config.threshold
                next_settings = now + .025
            bluetooth_rms = reader.poll(now)
            features = spectrum_reader.poll(now)
            rms = reaction_rms(bluetooth_rms, features)
            max_rms = max(max_rms, rms)
            previous_mode = state.mode
            fast = config.behavior == 'sound'
            flow_mode = fast and config.frequency_style == 'flow'
            state.update(now, rms, behavior=config.behavior, fast=fast, flow=flow_mode)
            if state.mode != previous_mode:
                print(f'Mode: {state.mode} (RMS={rms:.4f}).', flush=True)
            punch.update(now, features, config.threshold,
                         config.punch if config.frequency_style == 'punch' else 45)
            warble.update(dt, punch.level, punch.bands)
            sections.update(now, features, config.threshold, config.sections_hz)
            section_mode = fast and config.frequency_style == 'sections'
            spectral_active = bool(config.color_source == 'spectrum' and state.mode == 'sound'
                                   and features and features['rms'] >= config.threshold
                                   and max(features['bands']) > 0 and not section_mode)
            render_scene = 'spectrum' if spectral_active else config.scene
            sequence_active = not fast and config.scene == 'sequence'
            sequence_offset = sequence_motion.update(now, config.selected_combo,
                                                     config.sequence_speed if sequence_active else 0.)
            marching = sequence_active and config.sequence_speed > 0
            if strip is not None:
                use_flow = flow_mode and features is not None
                if use_flow != (flow is not None):
                    flow = Flow(pixel_count) if use_flow else None
                    transition = display_pixels
                    transition_start = now
                if use_flow:
                    flow.update(dt, features, config.threshold, config.flow_motion, config.flow_pulse)
                    previous_pixels = np.asarray(flow.frame())
                    # Flow has already shaped the light at each group. Normalizing
                    # here would erase both the pulse and the spatial accents.
                    display_pixels = previous_pixels * state.gain
                else:
                    if section_mode:
                        pixels = sections.frame(pixel_count, args.count, state.gain)
                    elif fast and features:
                        pixels = punch.frame(pixel_count, features, state.gain)
                        if config.frequency_style == 'warble':
                            pixels = warble.frame(pixels, args.count)
                    else:
                        pixels = frame(pixel_count, now - start, state, render_scene, config.color,
                                       config.white, features, config.selected_combo, args.count, sequence_offset)
                    desired = np.array(pixels, dtype=float)
                    # Marching preserves whole groups and black gaps.
                    previous_pixels = desired if marching else smooth_pixels(
                        previous_pixels, desired, dt, fast=bool(fast and features), quiet=state.mode == 'quiet')
                    display_pixels = (absolute_sound_pixels(previous_pixels, state.gain)
                                      if fast else previous_pixels)
                # Blend the actual commands across both edges of Flow, including
                # FFT loss and recovery. Never lift a dim frame to full on exit.
                if not fast:
                    transition = None
                if transition is not None:
                    t = min(1., (now - transition_start) / .45)
                    display_pixels = transition + (display_pixels - transition) * (t * t * (3 - 2 * t))
                    if t == 1.:
                        transition = None
                brightness = master_brightness(brightness, config.brightness, dt)
                strip.setBrightness(round(brightness))
                for i, rgb in enumerate(display_pixels):
                    strip.setPixelColor(i, Color(*(round(c) for c in rgb)))
                strip.show()
            if args.status_file and now >= next_status:
                try:
                    atomic_json(args.status_file, {
                        **reader.status(now), **spectrum_reader.status(now),
                        'version': VERSION, 'state': 'running', 'updated_at': time.time(),
                        'pid': os.getpid(), 'target': args.target,
                        'output_gpios': output_gpios,
                        'pixel_count': pixel_count,
                        'blocks_per_strip': args.count,
                        'strip_count': len(output_gpios),
                        'uptime_seconds': round(now - start, 1), 'scene': config.scene,
                        'brightness_percent': round(config.brightness / 255 * 100),
                        'mode': state.mode, 'behavior': config.behavior, 'color': config.color,
                        'white': config.white, 'color_source': config.color_source,
                        'frequency_style': config.frequency_style,
                        'flow_motion': config.flow_motion, 'flow_pulse': config.flow_pulse,
                        'punch': config.punch,
                        'color_delta': config.color_delta,
                        'sections_hz': config.sections_hz,
                        'combo': config.combo,
                        'sequence_speed': config.sequence_speed,
                        'sequence_offset': sequence_offset,
                        'render_hz': render_rate.hz(now),
                        'render_input_age_ms': spectrum_reader.frame_age_ms,
                        'render_fft_hz': spectrum_reader.applied.hz(now),
                        'spectrum_active': spectral_active,
                        'effect_active': bool(state.mode == 'sound' and features and
                                              max(features['bands']) > 0) if section_mode else spectral_active,
                        'strip_preview': output_preview(display_pixels, brightness),
                        'output_gain_percent': round(state.gain * 100),
                        'reaction_source': 'spectrum' if features is not None else 'bluetooth',
                        'bluetooth_rms': round(bluetooth_rms, 5),
                        'rms': round(rms, 5),
                        'settings_error': watcher.error,
                    })
                    last_status_error = None
                except OSError as error:
                    if str(error) != last_status_error:
                        print(f'Status write failed: {error}', flush=True)
                        last_status_error = str(error)
                next_status = now + .08
            period = 1 / (60 if fast else 30)
            next_render += period
            finished = time.monotonic()
            if next_render < finished:
                next_render += (math.floor((finished - next_render) / period) + 1) * period
            time.sleep(max(0, next_render - time.monotonic()))
        print(f'Audio blocks={reader.blocks}, max RMS={max_rms:.3f}, peak={reader.peak:.3f}', flush=True)
    finally:
        try:
            if strip is not None:
                try:
                    if initialized:
                        for i in range(pixel_count):
                            strip.setPixelColor(i, 0)
                        strip.show()
                        time.sleep(0.05)
                        print('LEDs cleared.', flush=True)
                finally:
                    strip._cleanup()
        finally:
            reader.close()
            if args.status_file:
                try:
                    Path(args.status_file).unlink(missing_ok=True)
                except OSError:
                    pass
            print('Audio and LED resources released.', flush=True)


if __name__ == '__main__':
    main()
