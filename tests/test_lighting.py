import importlib.util
from pathlib import Path
import unittest
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RpiLightStripCodes"))

spec = importlib.util.spec_from_file_location('lighting', Path(__file__).resolve().parents[1] / 'RpiLightStripCodes/addy_bluetooth.py')
lighting = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lighting)


class ModeTests(unittest.TestCase):
    def test_fresh_laptop_audio_drives_lights_when_bluetooth_is_silent(self):
        state = lighting.LightState(0)
        for tick in range(1, 121):
            rms = lighting.reaction_rms(0, {'rms': .1})
            state.update(tick / 60, rms, fast=True)
        self.assertEqual(state.mode, 'sound')
        self.assertGreater(state.gain, .99)

    def test_laptop_silence_is_authoritative_and_expiry_uses_bluetooth(self):
        self.assertEqual(lighting.reaction_rms(.1, {'rms': 0}), 0)
        self.assertEqual(lighting.reaction_rms(.1, None), .1)
        self.assertEqual(lighting.reaction_rms(0, None), 0)

    def test_standby_ignores_audio_until_sound_is_selected(self):
        state = lighting.LightState(0)
        state.update(60, .1, behavior='idle')
        self.assertEqual(state.mode, 'idle')
        self.assertEqual(state.mix, 0)
        state.update(60.1, .1, behavior='sound')
        self.assertEqual(state.mode, 'sound')

    def test_sound_never_enters_standby_during_silence(self):
        state = lighting.LightState(0)
        state.update(1, .1)
        for now in (2, 15, 60, 3600):
            state.update(now, 0)
            self.assertEqual(state.mode, 'quiet')
        state.update(3600.1, .1)
        self.assertEqual(state.mode, 'sound')
        never_heard = lighting.LightState(0)
        never_heard.update(1, 0)
        self.assertEqual(never_heard.mode, 'quiet')

    def test_below_threshold_noise_stays_quiet(self):
        state = lighting.LightState(0)
        for i in range(1, 100):
            state.update(i, .002)
        self.assertEqual(state.mode, 'quiet')
        self.assertLess(state.gain, .09)

    def test_crossfade_is_gradual_and_reversible(self):
        state = lighting.LightState(0)
        state.update(.03, .1)
        self.assertGreater(state.mix, 0)
        self.assertLess(state.mix, .05)
        for i in range(2, 100):
            state.update(i * .03, .1)
        before = state.mix
        state.update(4, .1, behavior='idle')
        self.assertEqual(state.mode, 'idle')
        self.assertGreater(state.mix, 0)
        self.assertLess(state.mix, before)

    def test_render_stays_colorful_lit_and_bounded(self):
        state = lighting.LightState(0)
        for count in (1, 100):
            for t in (0, 15, 70, 1000):
                for mix in (0, 0.5, 1):
                    state.mix = mix
                    pixels = lighting.frame(count, t, state)
                    self.assertEqual(len(pixels), count)
                    for rgb in pixels:
                        self.assertTrue(all(0 <= c <= 255 for c in rgb))
                        self.assertGreater(max(rgb), 100)
                        self.assertEqual(min(rgb), 0)

    def test_music_does_not_jump_hue(self):
        state = lighting.LightState(0)
        state.mix = 1
        a = lighting.frame(100, 5, state)
        state.envelope = 1
        b = lighting.frame(100, 5, state)
        for x, y in zip(a, b):
            self.assertEqual(x.index(min(x)), y.index(min(y)))

    def test_silence_dims_until_standby_is_explicitly_selected(self):
        state = lighting.LightState(0)
        for i in range(1, 31):
            state.update(i / 30, 0.1)
        for i in range(31, 61):
            state.update(i / 30, 0)
        self.assertEqual(state.mode, 'quiet')
        self.assertLess(state.gain, 0.13)
        for i in range(61, 451):
            state.update(i / 30, 0)
        self.assertEqual(state.mode, 'quiet')
        for i in range(451, 651):
            state.update(i / 30, 0, behavior='idle')
        self.assertGreater(state.gain, 0.95)
        state.update(22, 0.1)
        self.assertEqual(state.mode, 'sound')


class SceneTests(unittest.TestCase):
    def test_sound_brightness_is_absolute_at_full_and_thirty_percent_audio(self):
        colors = np.array([[255., 0., 128.], [20., 180., 255.]])
        full = lighting.absolute_sound_pixels(colors, 1)
        quiet_music = lighting.absolute_sound_pixels(colors * .3 ** 3, 1)
        np.testing.assert_allclose(full, quiet_music)
        np.testing.assert_allclose(full.max(axis=1), [255, 255])
        self.assertEqual(lighting.output_preview(full, 255), ['#ff0080', '#14b4ff'])
        self.assertEqual(lighting.output_preview(full, 128), ['#800040', '#0a5a80'])
        self.assertEqual(lighting.output_preview(full, 0), ['#000000', '#000000'])

    def test_absolute_sound_brightness_preserves_black_and_silence_dimming(self):
        pixels = lighting.absolute_sound_pixels([[0, 0, 0], [100, 50, 0]], .08)
        np.testing.assert_allclose(pixels, [[0, 0, 0], [20.4, 10.2, 0]])
        self.assertTrue(np.isfinite(pixels).all())

    def test_all_sound_effects_reach_the_same_brightness_after_color_smoothing(self):
        features = {'rms': .02, 'bands': [.3, .1, .2, .1, .2, .1]}
        punch, sections = lighting.Punch(0), lighting.Sections(0)
        state = lighting.LightState(0)
        for tick in range(1, 301):
            now = tick / 60
            punch.update(now, features)
            sections.update(now, features)
            state.update(now, features['rms'], fast=True)
        flow = lighting.Flow(100)
        flow.update(1 / 60, features)
        effects = [punch.frame(100, features, state.gain), flow.frame(),
                   sections.frame(100, 100, state.gain),
                   lighting.frame(100, now, state)]
        warble = lighting.Warble()
        warble.update(1, punch.level, punch.bands)
        effects.append(warble.frame(effects[0], 100))
        for index, effect in enumerate(effects):
            with self.subTest(effect=index):
                pixels = lighting.absolute_sound_pixels(effect, state.gain)
                peaks = pixels.max(axis=1)
                np.testing.assert_allclose(peaks[peaks > 0], 255)

    def test_white_tint_is_bounded_steady_and_preserves_original(self):
        state = lighting.LightState(0)
        self.assertEqual(lighting.white_rgb(50), (255, 205, 145))
        for tint in range(101):
            rgb = lighting.white_rgb(tint)
            self.assertTrue(all(0 <= c <= 255 for c in rgb))
            self.assertEqual(lighting.frame(2, 20, state, 'workshop', white=tint), [rgb] * 2)
        warm, cool = lighting.white_rgb(0), lighting.white_rgb(100)
        self.assertGreater(warm[0], warm[2])
        self.assertGreater(cool[2], cool[0])

    def test_colorways_move_stay_saturated_and_have_distinct_palettes(self):
        state = lighting.LightState(0)
        frames = []
        for scene in ('sunset', 'ocean', 'ember', 'candy'):
            a = lighting.frame(100, 0, state, scene)
            b = lighting.frame(100, 15, state, scene)
            self.assertNotEqual(a, b)
            self.assertTrue(all(min(rgb) == 0 and 100 < max(rgb) <= 255 for rgb in a + b))
            frames.append(a)
        self.assertEqual(len({tuple(frame) for frame in frames}), 4)

    def test_custom_color_keeps_hue_and_moves(self):
        state = lighting.LightState(0)
        a = lighting.frame(100, 0, state, 'custom', '#ff0080')
        b = lighting.frame(100, 15, state, 'custom', '#ff0080')
        self.assertNotEqual(a, b)
        self.assertTrue(all(g == 0 and 0 < blue < r <= 255 for r, g, blue in a + b))
        self.assertEqual(lighting.frame(2, 0, state, 'custom', '#000000'), [(0, 0, 0)] * 2)

    def test_workshop_is_steady_at_full_envelope(self):
        state = lighting.LightState(0)
        first = lighting.frame(100, 0, state, 'workshop')
        state.envelope = state.mix = 1
        self.assertEqual(first, lighting.frame(100, 100, state, 'workshop'))
        self.assertTrue(all(r > g > b for r, g, b in first))

    def test_white_follows_sound_dimming_and_preview_tracks_master(self):
        state = lighting.LightState(0)
        state.gain = .08
        self.assertLess(max(lighting.frame(1, 0, state, 'workshop')[0]), 25)
        self.assertEqual(lighting.output_preview([(255, 0, 128)], 0), ['#000000'])
        self.assertEqual(lighting.output_preview([(255, 0, 128)], 255), ['#ff0080'])
        self.assertEqual(lighting.output_preview(None, 255), [])

    def test_aurora_is_colored_and_moves(self):
        state = lighting.LightState(0)
        a = lighting.frame(100, 0, state, 'aurora')
        b = lighting.frame(100, 15, state, 'aurora')
        self.assertNotEqual(a, b)
        self.assertTrue(all(min(rgb) == 0 and max(rgb) > 100 for rgb in a + b))

    def test_idle_override_does_not_react_to_loud_audio(self):
        state = lighting.LightState(0)
        state.update(1, 1.0, behavior='idle')
        self.assertEqual(state.mode, 'idle')
        self.assertEqual(state.mix, 0)


if __name__ == '__main__':
    unittest.main()
