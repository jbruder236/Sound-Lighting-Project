"""Changing the number of strips must preserve strip 1's existing output pin."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from addy_bluetooth import OUTPUT_GPIOS, output_strip


class OutputLayoutTests(unittest.TestCase):
    def test_single_pwm_keeps_strip_one_on_gpio18_and_pcm_stays_gpio21(self):
        driver = SimpleNamespace(PixelStrip=Mock(), ws=SimpleNamespace(WS2811_STRIP_GBR=123))
        with patch.dict(sys.modules, rpi_ws281x=driver), patch('addy_bluetooth.Path.exists', return_value=False):
            for output, pin in [('pwm', 18), ('pcm', 21)]:
                self.assertEqual(OUTPUT_GPIOS[output], (pin,))
                output_strip(output, 100, 48)
                driver.PixelStrip.assert_called_with(100, pin, 800000, 10, False, 48, 0, 123)
            output_strip('pwm13', 100, 48)
            driver.PixelStrip.assert_called_with(100, 13, 800000, 10, False, 48, 1, 123)
        self.assertEqual(OUTPUT_GPIOS['dual-pwm'], (18, 13))

    def test_both_pwm_modes_reject_an_active_analog_audio_driver(self):
        driver = SimpleNamespace(PixelStrip=Mock(), ws=SimpleNamespace(WS2811_STRIP_GBR=123))
        with patch.dict(sys.modules, rpi_ws281x=driver), patch('addy_bluetooth.Path.exists', return_value=True):
            for output in ('pwm', 'pwm13', 'dual-pwm'):
                with self.assertRaisesRegex(RuntimeError, 'analog audio disabled'):
                    output_strip(output, 100, 48)
        driver.PixelStrip.assert_not_called()
