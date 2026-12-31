"""Musical response, motion bounds and the final commands sent to the driver."""
import colorsys
import contextlib
import io
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
import addy_bluetooth as lighting
from flow import Flow
from spectrum import PUNCH_HUES


def music(bands, rms=.1):
    return {'rms': rms, 'bands': bands}


BASS = music([1, 0, 0, 0, 0, 0])
AIR = music([0, 0, 0, 0, 1, 0])
MIX = music([.1, .1, .3, .3, .1, .1])
DT = 1 / 60


def values(flow):
    return np.max(flow.frame(), axis=1) / 255


def hues(flow):
    return np.array([colorsys.rgb_to_hsv(*rgb)[0] for rgb in flow.frame()])


class FlowTests(unittest.TestCase):
    def test_first_frame_reacts_and_brightness_releases_more_slowly_than_it_rises(self):
        flow = Flow(100)
        flow.update(DT, MIX)
        first = np.array(flow.frame())
        initial = values(flow)
        flow.update(DT, dict(BASS, rms=.4))
        later = np.array(flow.frame())
        self.assertTrue(np.all(values(flow) > initial))
        self.assertGreater(np.count_nonzero(np.any(first.round() != later.round(), axis=1)), 75)
        self.assertLess(np.abs(later - first).max(), 15)
        for _ in range(5):
            flow.update(DT, dict(BASS, rms=.4))
        high = values(flow)
        self.assertGreater(high.mean() - initial.mean(), .1)
        for _ in range(6):
            flow.update(DT, dict(BASS, rms=.04))
        self.assertGreater(high.mean(), values(flow).mean())
        self.assertGreater(values(flow).mean(), initial.mean())

    def test_saturated_ordered_strip_and_solo_band_mapping(self):
        for count in (1, 37, 100, 200):
            flow = Flow(count)
            flow.update(DT, MIX)
            pixels = np.asarray(flow.frame())
            self.assertEqual(pixels.shape, (count, 3))
            np.testing.assert_allclose(pixels.min(axis=1), 0)
            self.assertTrue(np.all(np.diff(hues(flow)) >= 0))
            self.assertEqual(set(lighting.output_preview(pixels, 0)), {'#000000'})
        for band, hue in enumerate(PUNCH_HUES):
            flow = Flow(101)
            flow.update(DT, music([int(band == i) for i in range(6)]))
            self.assertAlmostEqual(hues(flow)[50], hue, delta=.01)

    def test_same_music_at_different_recording_levels_has_the_same_response(self):
        normal, soft = Flow(11), Flow(11)
        for f in (MIX, BASS, AIR, MIX) * 10:
            rms = .3 if f is BASS else .08
            normal.update(DT, dict(f, rms=rms))
            soft.update(DT, music([v * .1 for v in f['bands']], rms * .1))
            np.testing.assert_allclose(normal.frame(), soft.frame(), atol=1e-9)

    def test_controls_have_wide_independent_ranges_on_a_common_passage(self):
        def render(motion=50, pulse=50):
            flow = Flow(20)
            colors, levels = [], []
            for frame in range(240):
                low = frame % 60 < 30
                bands = [.31, .27, .20, .10, .08, .04] if low else [.09, .16, .26, .20, .18, .11]
                flow.update(DT, music(bands, .15 if low else .035), motion=motion, pulse=pulse)
                colors.append(hues(flow))
                levels.append(values(flow))
            return np.array(colors), np.array(levels)
        color, light = render()
        slow, fast = render(motion=0), render(motion=100)
        steady, deep = render(pulse=0), render(pulse=100)
        for _, levels in (slow, fast):
            np.testing.assert_allclose(levels, light)
        for span, _ in (steady, deep):
            np.testing.assert_allclose(span, color, atol=1e-10)
        np.testing.assert_allclose(steady[1], 1.)
        self.assertGreater(np.ptp(light[60:].mean(axis=1)), .20)
        self.assertGreater(np.ptp(deep[1][60:].mean(axis=1)), .55)
        self.assertTrue(np.all((deep[1] >= .06) & (deep[1] <= 1.)))

        def travel(angles):
            return np.abs(np.diff(angles[60:], axis=0)).mean()
        self.assertLess(travel(slow[0]) * 3, travel(color))
        self.assertLess(travel(color) * 2, travel(fast[0]))
        self.assertGreater(np.ptp(color[60:, 10]), .06)

    def test_local_accent_survives_constant_rms(self):
        flow = Flow(100)
        flow.update(DT, MIX)
        for _ in range(8):
            flow.update(DT, AIR)
        light = values(flow)
        self.assertGreater(light[80] - light[0], .12)
        self.assertLess(np.max(np.abs(np.diff(light))), .025)

    def test_reversals_slider_edits_and_stalls_are_bounded(self):
        flow = Flow(100)
        flow.update(DT, AIR)
        for i in range(300):
            motion = [50, 100, 0][i // 100]
            dt = [0, 2.5, .005, .028, DT][i % 5]
            angle, value = hues(flow), values(flow)
            flow.update(dt, BASS if i % 40 < 20 else AIR, motion=motion, pulse=i % 101)
            after = hues(flow)
            limit = {0: 15, 50: 94, 100: 285}[motion]
            self.assertLessEqual(np.max(abs(after - angle)) * 360, limit * min(dt, 1/30) + 1e-9)
            self.assertLessEqual(np.max(abs(values(flow) - value)), 3.3 * min(dt, 1/30) + 1e-9)
            self.assertGreaterEqual(np.min(np.diff(after)), -1e-9)
            self.assertLess(np.abs(np.diff(np.array(flow.frame()), axis=0)).max(), 46)

    def test_matching_time_has_similar_motion_across_render_rates(self):
        def step(hz):
            flow = Flow(21)
            flow.update(1 / hz, MIX)
            for _ in range(hz // 2):
                flow.update(1 / hz, dict(BASS, rms=.25))
            return hues(flow), values(flow)
        nominal = step(60)
        for hz in (30, 90, 120):
            np.testing.assert_allclose(step(hz), nominal, atol=.012)

    def test_hold_through_gaps_and_relearn_a_quieter_track(self):
        flow = Flow(100)
        flow.update(DT, AIR)
        flow.update(DT, BASS)
        previous = flow.frame()
        for packet in (None, music(BASS['bands'], .0029), music([0]*6)):
            flow.update(DT, packet)
            self.assertEqual(flow.frame(), previous)
        for _ in range(120):
            flow.update(DT, music([0]*6, 0))
        for _ in range(90):
            flow.update(DT, dict(MIX, rms=.005))
        new_track = Flow(100)
        new_track.update(DT, MIX)
        np.testing.assert_allclose(values(flow), values(new_track), atol=.001)
        state = lighting.LightState(0)
        state.update(DT, .1, fast=True, flow=True)
        for i in range(2, 11):
            state.update(i * DT, 0, fast=True, flow=True)
            self.assertEqual(state.gain, 1.)
        self.assertEqual(state.mode, 'quiet')
        for i in range(11, 121):
            state.update(i * DT, 0, fast=True, flow=True)
        self.assertAlmostEqual(state.gain, .08, delta=.003)
        state.update(121 * DT, .1, fast=True, flow=True)
        self.assertTrue(.08 < state.gain < .2)
        self.assertEqual(lighting.master_brightness(204, 0, DT), 0)

    def test_driver_gets_the_pulse_and_no_step_to_full_during_fft_loss(self):
        # Run the actual render loop, with a fake clock, audio input, and strip.
        # Testing Flow alone wouldn't catch normalization at the driver boundary.
        clock = Mock()
        clock.now = 0.
        clock.monotonic.side_effect = lambda: clock.now
        clock.sleep.side_effect = lambda dt: setattr(clock, 'now', clock.now + dt)
        strip = Mock()
        frames = []

        def record(index, rgb):
            if index == 0 and rgb:
                frames.append((clock.now, max(rgb)))
        strip.setPixelColor.side_effect = record

        def features(now):
            if 2.4 <= now < 3.:
                return None
            return dict(MIX, rms=.12 if now < 1.5 or now >= 3. else .012)
        audio = Mock(blocks=1, peak=.12)
        audio.poll.return_value = .12
        fft = Mock()
        fft.poll.side_effect = features
        driver = SimpleNamespace(Color=lambda *rgb: rgb)
        args = ['lights', '--seconds', '4', '--mode', 'sound', '--count', '10', '--brightness', '128']
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(patch.object(sys, 'argv', args))
            stack.enter_context(patch.dict(sys.modules, rpi_ws281x=driver))
            stack.enter_context(patch.object(lighting.os, 'geteuid', return_value=0, create=True))
            stack.enter_context(patch.object(lighting, 'signal'))
            stack.enter_context(patch.object(lighting, 'time', clock))
            stack.enter_context(patch.object(lighting, 'AudioReader', return_value=audio))
            stack.enter_context(patch.object(lighting, 'SpectrumReader', return_value=fft))
            stack.enter_context(patch.object(lighting, 'output_strip', return_value=strip))
            lighting.main()
        strip.setBrightness.assert_called_with(128)
        times, levels = np.array(frames).T

        def at(t):
            return levels[np.searchsorted(times, t)]

        self.assertGreater(at(1.4) - at(2.3), 40)
        self.assertEqual(at(2.95), 255)
        for edge in (2.4, 3.):
            i = np.searchsorted(times, edge)
            self.assertLess(abs(levels[i] - levels[i - 1]), 3)
        self.assertAlmostEqual(at(3.9), at(1.4), delta=2)
