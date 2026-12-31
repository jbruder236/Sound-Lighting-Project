import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from timing_stats import TimingStats


class TimingTests(unittest.TestCase):
    def packet(self, stamp, fft, rtt, age):
        return dict(control_connected=True, spectrum_age_ms=age,
                    publisher=dict(fresh=True, pid=1, fft_at=stamp, reply_at=stamp,
                                   fft_ms=fft, ssh_rtt_ms=rtt))

    def test_rolling_mean_uses_new_observations_not_redraws(self):
        stats = TimingStats()
        first = self.packet(1, .2, 10, 20)
        stats.update(first, 1)
        stats.update(first, 1.01)
        stats.update(first, 1.02)
        stats.update(self.packet(2, .4, 30, 60), 2)
        rows = stats.rows()
        self.assertAlmostEqual(rows[0][2], .3)
        self.assertEqual(rows[1][2], 20)
        self.assertEqual(rows[2][2], 40)
        self.assertEqual(len(stats.samples['FFT compute']), 2)
        stats.update(self.packet(11.1, .8, 50, 80), 11.1)
        self.assertAlmostEqual(stats.rows()[0][2], .6)

    def test_outage_is_missing_not_zero_and_history_expires(self):
        stats = TimingStats()
        stats.update(self.packet(1, .2, 10, 800), 1)
        stats.update({'control_connected': False, 'publisher': {'fresh': False}}, 2)
        for _, current, mean in stats.rows():
            self.assertIsNone(current)
            self.assertIsNotNone(mean)
        stats.update({}, 12)
        self.assertTrue(all(current is None and mean is None for _, current, mean in stats.rows()))

    def test_stale_and_nonfinite_timings_are_not_current(self):
        stats = TimingStats()
        stats.update(self.packet(1, math.nan, math.inf, -1), 1)
        self.assertTrue(all(mean is None for _, _, mean in stats.rows()))
        stats.update(self.packet(1, .2, 10, 1200), 3)
        self.assertIsNone(stats.rows()[0][1])
        self.assertIsNone(stats.rows()[1][1])
        self.assertEqual(stats.rows()[2][1], 1200)  # Expired data age remains informative.
