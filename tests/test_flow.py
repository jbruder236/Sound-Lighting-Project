"""Motion and brightness checks on the same commands that reach the strip."""
import colorsys
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from addy_bluetooth import LightState, absolute_sound_pixels, master_brightness, output_preview
from flow import Flow, DEFAULT_SPEED, MAX_SPEED, MIN_SPEED
from spectrum import PUNCH_HUES


def music(bands, rms=.1):
    return {'rms': rms, 'bands': bands}


BASS = music([1, 0, 0, 0, 0, 0])
AIR = music([0, 0, 0, 0, 1, 0])
MIX = music([.1, .1, .3, .3, .1, .1])
DT = 1 / 60


class FlowTests(unittest.TestCase):
    def test_musical_changes_reach_the_first_frame_without_recoloring_the_room(self):
        flow = Flow(100)
        flow.update(DT, MIX)
        first = absolute_sound_pixels(flow.frame(), 1.)
        flow.update(DT, BASS)
        next_frame = absolute_sound_pixels(flow.frame(), 1.)
        changed = sum(a != b for a, b in zip(output_preview(first, 204), output_preview(next_frame, 204)))
        self.assertGreater(changed, 25)
        self.assertLess(np.abs(next_frame - first).max(), 5)
        for _ in range(5):
            flow.update(DT, BASS)
        self.assertGreater(np.abs(np.asarray(flow.frame()) - first).max(), 12)

    def test_saturated_ordered_colors_keep_their_level_at_any_audible_volume(self):
        for count in (1, 37, 100, 200):
            flow = Flow(count)
            flow.update(DT, MIX)
            pixels = np.asarray(flow.frame())
            self.assertEqual(pixels.shape, (count, 3))
            np.testing.assert_allclose(pixels.max(axis=1), 255)
            np.testing.assert_allclose(pixels.min(axis=1), 0)
            hues = [colorsys.rgb_to_hsv(*rgb)[0] for rgb in pixels]
            self.assertEqual(hues, sorted(hues))
            flow.update(DT, music([v * .1 for v in MIX['bands']], rms=.01))
            np.testing.assert_allclose(flow.frame(), pixels, atol=1e-9)
            self.assertEqual(set(output_preview(pixels, 0)), {'#000000'})

    def test_each_solo_band_can_take_the_center(self):
        for band, hue in enumerate(PUNCH_HUES):
            flow = Flow(101)
            flow.update(DT, music([int(band == i) for i in range(6)]))
            self.assertAlmostEqual(colorsys.rgb_to_hsv(*flow.frame()[50])[0], hue, delta=.01)

    def test_travel_is_limited_in_strip_coordinates_even_after_a_pause_or_speed_edit(self):
        flow = Flow(100)
        flow.update(DT, AIR)
        for speed in (MAX_SPEED, MIN_SPEED, DEFAULT_SPEED):
            for dt in [DT] * 30 + [0, .005, .028, 2.5]:
                previous = np.array(flow.edges)
                flow.update(dt, BASS, speed=speed)
                self.assertLessEqual(np.abs(previous - flow.edges).max(), min(dt, 1/30) * speed / 100 + 1e-12)
                self.assertEqual(flow.edges, sorted(flow.edges))

    def test_matching_time_has_similar_motion_across_frame_rates(self):
        def edges(hz, speed):
            flow = Flow(100)
            flow.update(1/hz, AIR)
            for _ in range(hz):
                flow.update(1/hz, BASS, speed=speed)
            return np.array(flow.edges)
        nominal = edges(60, DEFAULT_SPEED)
        for hz in (30, 90, 120):
            np.testing.assert_allclose(edges(hz, DEFAULT_SPEED), nominal, atol=.003)
        self.assertGreater(nominal[0] - edges(60, MIN_SPEED)[0], .08)
        self.assertGreater(edges(60, MAX_SPEED)[0] - nominal[0], .08)

    def test_extreme_reversals_stay_soft_in_space_and_time(self):
        flow = Flow(100)
        previous = None
        for i in range(600):
            flow.update(DT, BASS if i < 60 or (i > 240 and (i // 6) % 2) else AIR)
            pixels = absolute_sound_pixels(flow.frame(), 1.)
            if previous is not None:
                self.assertLess(np.abs(pixels - previous).max(), 10)
            self.assertLess(np.abs(np.diff(pixels, axis=0)).max(), 40)
            previous = pixels

    def test_silence_holds_color_and_short_gaps_do_not_pump_brightness(self):
        flow = Flow(100)
        flow.update(DT, AIR)
        flow.update(DT, BASS)
        previous = flow.frame()
        for packet in (None, music(BASS['bands'], .0029), music([0]*6)):
            flow.update(DT, packet)
            self.assertEqual(flow.frame(), previous)
        state = LightState(0)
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
        self.assertEqual(master_brightness(204, 0, DT), 0)
