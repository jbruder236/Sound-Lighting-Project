"""Patterns must survive saving and match every physical addressable position."""
from dataclasses import asdict
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from sequences import ColorCombo, ColorRun, NEON_ANTS, SequenceMotion, sequence_colors, sequence_pixels
from settings import Settings, saved_settings
from addy_bluetooth import LightState, frame, output_preview


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.combo = ColorCombo('Test', (ColorRun('#ff0000', 3), ColorRun('#0000ff', 2)))

    def test_exact_runs_repeat_truncate_and_restart_per_strip(self):
        expected = ['#ff0000'] * 3 + ['#0000ff'] * 2 + ['#ff0000'] * 2
        self.assertEqual(sequence_colors(self.combo, 7, 2), expected * 2)
        self.assertEqual(sequence_colors(self.combo, 1), ['#ff0000'])
        self.assertEqual(sequence_colors(self.combo, 4), expected[:4])

    def test_engine_matches_design_and_full_telemetry_including_master(self):
        state = LightState(0)
        pixels = frame(200, 30, state, 'sequence', combo=self.combo, blocks_per_strip=100)
        self.assertEqual(pixels, sequence_pixels(self.combo, 100, 2))
        self.assertEqual(output_preview(pixels, 255), sequence_colors(self.combo, 100, 2))
        self.assertEqual(len(output_preview(pixels, 128)), 200)
        self.assertEqual(output_preview(pixels, 128)[0], '#800000')
        self.assertEqual(output_preview(pixels, 0), ['#000000'] * 200)
        state.gain = .08
        self.assertEqual(frame(1, 0, state, 'sequence', combo=self.combo), [(20, 0, 0)])

    def test_black_runs_and_overlong_runs_are_not_interpolated(self):
        combo = ColorCombo('Dark gaps', (ColorRun('#ffffff', 1), ColorRun('#000000', 2)))
        self.assertEqual(sequence_pixels(combo, 5), [(255, 255, 255), (0, 0, 0), (0, 0, 0), (255, 255, 255), (0, 0, 0)])
        combo = ColorCombo('Long', (ColorRun('#abcdef', 2000), ColorRun('#ff0000', 1)))
        self.assertEqual(sequence_colors(combo, 100), ['#abcdef'] * 100)

    def test_marching_preset_preserves_exact_colors_and_wraps_the_pattern(self):
        self.assertEqual([(r.color, r.leds) for r in NEON_ANTS.colors],
                         [('#540d6e', 1), ('#3bceac', 1), ('#ee4266', 1)])
        colors = [run.color for run in NEON_ANTS.colors]
        for offset in range(7):
            expected = [colors[(i - offset) % 3] for i in range(100)]
            # 100 isn't divisible by three: rotating a cropped strip creates a seam.
            self.assertEqual(sequence_colors(NEON_ANTS, 100, 2, offset), expected * 2)
            pixels = frame(200, 100, LightState(0), 'sequence', combo=NEON_ANTS,
                           blocks_per_strip=100, sequence_offset=offset)
            self.assertEqual(output_preview(pixels, 255), expected * 2)
        dark = ColorCombo('Dark ants', (ColorRun('#ffffff', 1), ColorRun('#000000', 2)))
        self.assertEqual(sequence_colors(dark, 5, offset=1),
                         ['#000000', '#ffffff', '#000000', '#000000', '#ffffff'])

    def test_speed_changes_pause_resume_and_long_gaps_preserve_phase(self):
        motion = SequenceMotion(0)
        self.assertEqual(motion.update(0, NEON_ANTS, 1), 0)
        self.assertEqual(motion.update(.75, NEON_ANTS, 2), 0)
        self.assertAlmostEqual(motion.phase, .75)
        self.assertEqual(motion.update(1, NEON_ANTS, 0), 1)
        self.assertAlmostEqual(motion.phase, 1.25)
        self.assertEqual(motion.update(3600, NEON_ANTS, 4), 1)
        self.assertAlmostEqual(motion.phase, 1.25)
        self.assertEqual(motion.update(3600.5, NEON_ANTS, 4), 0)
        self.assertAlmostEqual(motion.phase, .25)
        self.assertEqual(motion.update(3601, self.combo, 0), 0)

    def test_scroll_speed_validation_and_legacy_default(self):
        self.assertEqual(saved_settings('{"scene":"sequence"}').sequence_speed, 0)
        for speed in (0, .25, 1.5, 12):
            settings = Settings.parse({'sequence_speed': speed})
            self.assertEqual(saved_settings(json.dumps(asdict(settings))).sequence_speed, speed)
        for speed in (-.1, 12.1, True, '3', None, float('nan'), float('inf')):
            with self.subTest(speed=speed), self.assertRaises(ValueError):
                Settings.parse({'sequence_speed': speed})

    def test_settings_defaults_legacy_roundtrip_and_name_normalization(self):
        self.assertEqual(saved_settings('{"color":"#123456"}').color, '#123456')
        combo = asdict(self.combo)
        combo['colors'][0]['color'] = '#ABCDEF'
        settings = Settings.parse({'scene': 'sequence', 'combos': [combo], 'combo': 'Test'})
        self.assertEqual(settings.selected_combo.colors[0].color, '#abcdef')
        self.assertEqual(saved_settings(json.dumps(asdict(settings))), settings)
        self.assertEqual(Settings.parse(asdict(Settings())), Settings())

    def test_invalid_counts_colors_names_and_selections_are_rejected(self):
        for count in (0, -1, 2001, True, 1.5, '5', None):
            combo = asdict(self.combo)
            combo['colors'][0]['leds'] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                ColorCombo.parse(combo)
        for color in ('red', '#123', '#gg00ff', None):
            with self.subTest(color=color), self.assertRaises(ValueError):
                ColorCombo.parse({'name': 'Test', 'colors': [{'color': color, 'leds': 1}]})
        for colors in ([], [asdict(ColorRun('#ffffff', 1))] * 33, None):
            with self.assertRaises(ValueError):
                ColorCombo.parse({'name': 'Test', 'colors': colors})
        for name in ('', '  ', 'a' * 41, 'one\ntwo', None):
            with self.assertRaises(ValueError):
                ColorCombo.parse(asdict(self.combo) | {'name': name})
        for changes in ({'combos': []}, {'combo': 'missing'}, {'combos': None},
                        {'combos': [asdict(self.combo)] * 2, 'combo': 'Test'},
                        {'combos': [asdict(self.combo), asdict(self.combo) | {'name': 'test'}], 'combo': 'Test'}):
            with self.assertRaises(ValueError):
                Settings.parse(changes)
