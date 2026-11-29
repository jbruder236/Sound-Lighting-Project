"""Color continuity, native-block travel, timing changes, and missing FFT."""
import colorsys
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from sections import BLACK, COLORS, Sections, SongColor, hue_delta


def packet(band, rms=.1):
    return {'rms': rms, 'bands': [float(i == band) for i in range(6)]}


def hue(rgb):
    return colorsys.rgb_to_hsv(*rgb)[0]


class SongColorTests(unittest.TestCase):
    def test_narrow_palette_expands_around_its_own_color_including_red_seam(self):
        for center in (.0, .13, .45, .82):
            with self.subTest(center=center):
                profile = SongColor()
                source, output = [], []
                for tick in range(60 * 60):
                    raw = (center + .015 * math.sin(tick / 60 * math.tau / 8)) % 1
                    mapped = profile.normalize(raw, 1 / 60)
                    if tick >= 50 * 60:
                        source.append(hue_delta(center, raw))
                        output.append(hue_delta(center, mapped))
                expansion = (max(output) - min(output)) / (max(source) - min(source))
                self.assertGreater(expansion, 2.5)
                self.assertLess(expansion, 3.1)
                self.assertLess(abs(sum(output) / len(output)), .015)

    def test_already_broad_song_keeps_its_range(self):
        profile = SongColor()
        for tick in range(90 * 60):
            raw = (.4 + .18 * math.sin(tick / 60 * math.tau / 8)) % 1
            mapped = profile.normalize(raw, 1 / 60)
            if tick >= 80 * 60:
                self.assertAlmostEqual(raw, mapped)

    def test_constant_color_does_not_drift_or_invent_variation(self):
        for color in (.01, .4, .99):
            profile = SongColor()
            for _ in range(60 * 60):
                self.assertAlmostEqual(profile.normalize(color, 1 / 60), color)

    def test_reference_adapts_over_about_thirty_seconds(self):
        profile = SongColor()
        profile.normalize(.98, 0)
        for _ in range(30 * 60):
            profile.normalize(.03, 1 / 60)
        shift = hue_delta(.98, profile.center)
        self.assertGreater(shift, .025)
        self.assertLess(shift, .04)
        for _ in range(120 * 60):
            mapped = profile.normalize(.03, 1 / 60)
        self.assertLess(abs(hue_delta(.03, mapped)), .001)

    def test_large_palette_change_is_not_exaggerated(self):
        profile = SongColor()
        for _ in range(30 * 60):
            profile.normalize(.1, 1 / 60)
        self.assertLess(abs(hue_delta(.45, profile.normalize(.45, 1 / 60))), .001)

    def test_adaptation_uses_elapsed_time_not_number_of_frames(self):
        outputs = []
        for rate in (30, 60, 120):
            profile = SongColor()
            for tick in range(40 * rate + 1):
                mapped = profile.normalize(.4 + .02 * math.sin(tick / rate), 1 / rate)
            outputs.append(mapped)
        self.assertLess(max(outputs) - min(outputs), .001)


class SectionsTests(unittest.TestCase):
    def test_song_reference_ignores_silence_missing_and_neutral_features(self):
        wave = Sections(0)
        neutral = {'rms': .1, 'bands': [.5, 0, 0, .5, 0, 0]}
        wave.update(0, neutral)
        self.assertIsNone(wave.song_color.center)
        self.assertEqual(wave.frame(1, 100, 1), [BLACK])
        for tick in range(1, 601):
            wave.update(tick / 60, packet((tick // 120) % 3))
        before = vars(wave.song_color).copy()
        for tick in range(601, 2401):
            wave.update(tick / 60, (None, neutral, packet(5, rms=0))[tick % 3])
        self.assertEqual(vars(wave.song_color), before)

    def test_song_contrast_survives_smoothing_and_preserves_smooth_full_brightness(self):
        wave = Sections(0, hz=60)
        raw_hues, shown_hues = [], []
        previous = None
        for tick in range(50 * 60):
            change = .05 * math.sin(tick / 60 * math.tau / 8)
            bands = [.55 + change, .45 - change, 0, 0, 0, 0]
            wave.update(tick / 60, {'rms': .1, 'bands': bands}, hz=60)
            shown = wave.frame(1, 100, 1)[0]
            self.assertEqual(max(shown), 255)
            if previous is not None:
                self.assertLessEqual(max(abs(a-b) for a, b in zip(previous, shown)), 7)
            previous = shown
            if tick >= 40 * 60:
                raw_hues.append(hue([sum(b ** 1.5 * c[k] for b, c in zip(bands, COLORS))
                                     for k in range(3)]))
                shown_hues.append(wave.hue)
        self.assertGreater(max(shown_hues) - min(shown_hues),
                           2 * (max(raw_hues) - min(raw_hues)))

    def test_abrupt_band_changes_make_a_smooth_contour_at_both_rate_limits(self):
        for hz in (5, 60):
            with self.subTest(hz=hz):
                wave = Sections(0, hz=hz)
                wave.update(0, packet(0), hz=hz)
                previous = wave.frame(100, 100, 1)
                colors = set()
                for tick in range(1, 361):
                    wave.update(tick / 60, packet((tick // 15) % 6), hz=hz)
                    frame = wave.frame(100, 100, 1)
                    colors.add(frame[0])
                    self.assertLessEqual(max(abs(a-b) for x, y in zip(previous, frame)
                                             for a, b in zip(x, y)), 7)
                    self.assertTrue(all(max(rgb) == 255 and min(rgb) == 0 for rgb in frame))
                    self.assertLess(max(abs(hue_delta(hue(a), hue(b)))
                                        for a, b in zip(frame, frame[1:])), .2 / hz + .003)
                    previous = frame
                self.assertGreater(len(colors), 100)

    def test_sustained_new_note_reaches_its_color_without_jumping(self):
        wave = Sections(0)
        wave.update(0, packet(0))
        for tick in range(1, 241):
            wave.update(tick / 60, packet(4))
        self.assertLess(abs(hue_delta(hue(COLORS[4]), wave.hue)), .005)

    def test_samples_travel_at_five_through_sixty_blocks_per_second(self):
        for hz in (5, 8, 10, 20, 60):
            with self.subTest(hz=hz):
                wave = Sections(0, hz=hz)
                wave.update(0, packet(0), hz=hz)
                for tick in range(1, 121):
                    wave.update(tick / 120, packet(4), hz=hz)
                frame = wave.frame(100, 100, 1)
                self.assertEqual(sum(rgb != COLORS[0] for rgb in frame), hz)
                self.assertAlmostEqual(wave.next_sample, 1 + 1 / hz)

    def test_motion_blends_between_ticks_and_is_continuous_at_sample_boundary(self):
        wave = Sections(0, hz=5)
        wave.update(0, packet(0), hz=5)
        for tick in range(1, 31):
            wave.update(tick / 100, packet(4), hz=5)
        middle = wave.frame(100, 100, 1)
        self.assertLess(abs(hue_delta(0, hue(middle[1]))), abs(hue_delta(0, wave.history[0])))
        self.assertNotEqual(middle[1], COLORS[0])
        wave.update(.399999, packet(4), hz=5)
        before = wave.frame(100, 100, 1)
        wave.update(.400001, packet(4), hz=5)
        after = wave.frame(100, 100, 1)
        self.assertLessEqual(max(abs(a-b) for x, y in zip(before, after)
                                 for a, b in zip(x, y)), 1)

    def test_two_strips_repeat_one_hundred_blocks_with_bounded_memory(self):
        wave = Sections(0)
        for tick in range(1200):
            wave.update(tick / 60, packet((tick // 30) % 6))
        frame = wave.frame(200, 100, 1)
        self.assertEqual(len(wave.history), 100)
        self.assertEqual(frame[:100], frame[100:])
        self.assertGreater(len(set(frame[:100])), 50)
        for count in (1, 7, 101, 203):
            self.assertEqual(len(wave.frame(count, 100, 1)), count)

    def test_rate_change_keeps_contour_and_fractional_position(self):
        wave = Sections(0)
        wave.update(0, packet(0))
        for tick in range(1, 20):
            wave.update(tick / 60, packet(4))
        before = wave.frame(100, 100, 1)
        history, phase = list(wave.history), wave.phase
        wave.update(19 / 60, packet(4), hz=60)
        self.assertEqual(list(wave.history), history)
        self.assertEqual(wave.frame(100, 100, 1), before)
        self.assertAlmostEqual(wave.phase, phase)
        self.assertAlmostEqual(wave.next_sample - 19 / 60, (1 - phase) / 60)

    def test_color_easing_is_independent_of_sampling_rate(self):
        slow, fast = Sections(0, hz=5), Sections(0, hz=60)
        for tick in range(240):
            features = packet((tick // 30) % 6)
            slow.update(tick / 60, features, hz=5)
            fast.update(tick / 60, features, hz=60)
            self.assertEqual(slow.hue, fast.hue)

    def test_missing_silent_and_empty_spectrum_hold_color_for_shared_dimming(self):
        wave = Sections(0)
        wave.update(0, None)
        self.assertEqual(wave.frame(100, 100, 1), [BLACK] * 100)
        wave.update(.1, packet(0))
        for stamp, features in ((.2, None), (.3, packet(1, 0)),
                                (.4, {'rms': .1, 'bands': [0.] * 6})):
            wave.update(stamp, features)
            self.assertEqual(wave.frame(100, 100, 1), [COLORS[0]] * 100)
        self.assertEqual(wave.frame(200, 100, 0), [BLACK] * 200)
        self.assertEqual(wave.frame(100, 100, .08), [(20, 0, 0)] * 100)

    def test_stalled_render_fills_color_contour_without_black_gaps(self):
        wave = Sections(0)
        wave.update(0, packet(0))
        wave.update(.35, packet(4))
        self.assertGreater(len(set(wave.frame(100, 100, 1))), 3)
        for stamp in (.35, 3600):
            wave.update(stamp, packet(4))
            self.assertEqual(len(wave.history), 100)
            self.assertTrue(all(max(rgb) == 255 for rgb in wave.frame(100, 100, 1)))

    def test_sampling_preserves_color_across_audio_volume_changes(self):
        loud, quiet = Sections(0), Sections(0)
        for tick in range(120):
            bands = [.6, .4, .1, .2, .15, .05]
            loud.update(tick / 60, {'rms': .1, 'bands': bands})
            quiet.update(tick / 60, {'rms': .03, 'bands': [b * .3 for b in bands]})
        self.assertEqual(loud.frame(100, 100, 1), quiet.frame(100, 100, 1))

    def test_nearly_tied_bands_share_color_instead_of_switching_winners(self):
        waves = [Sections(0), Sections(0)]
        for wave, bands in zip(waves, ([.51, 0, .49, 0, 0, 0], [.49, 0, .51, 0, 0, 0])):
            wave.update(0, {'rms': .1, 'bands': bands})
            self.assertNotIn(wave.frame(1, 100, 1)[0], COLORS)
        self.assertLess(abs(hue_delta(waves[0].hue, waves[1].hue)), .02)

    def test_neutral_mixtures_keep_previous_hue_and_red_wrap_takes_short_path(self):
        wave = Sections(0)
        wave.update(0, packet(5))
        original = wave.hue
        wave.update(.1, {'rms': .1, 'bands': [.5, 0, 0, .5, 0, 0]})
        self.assertEqual(wave.hue, original)
        wave.update(.2, packet(0))
        self.assertGreater(wave.hue, original)
        self.assertLess(wave.hue, 1)
