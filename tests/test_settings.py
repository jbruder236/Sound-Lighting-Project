from dataclasses import asdict
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from settings import Settings, SettingsWatcher, atomic_json, read_settings


class SettingsTests(unittest.TestCase):
    def test_old_travel_limit_migrates_to_balanced_without_resetting_other_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            other = dict(behavior='sound', brightness=128, punch=82, color_delta=90)
            for speed in (5, 13, 28):
                atomic_json(path, dict(other, flow_speed=speed))
                migrated = read_settings(path)
                self.assertEqual(migrated, Settings.parse(other))
                self.assertEqual((migrated.flow_motion, migrated.flow_pulse), (50, 50))
                self.assertNotIn('flow_speed', asdict(migrated))
            atomic_json(path, dict(other, flow_speed=5, flow_motion=0, flow_pulse=100))
            saved = read_settings(path)
            atomic_json(path, asdict(saved))
            self.assertEqual((saved.flow_motion, saved.flow_pulse), (0, 100))
            self.assertEqual(read_settings(path), saved)

    def test_flow_controls_require_integer_percentages(self):
        for key in ('flow_motion', 'flow_pulse'):
            for value in (-1, 101, True, 12.5, '16', None):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    Settings.parse({key: value})

    def test_sections_rate_bounds_defaults_and_saved_settings(self):
        self.assertEqual(Settings.parse({'color_delta': 90}).sections_hz, 10)
        for hz in (5, 10, 20, 60):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'settings.json'
                atomic_json(path, asdict(Settings.parse({'sections_hz': hz})))
                self.assertEqual(read_settings(path).sections_hz, hz)
        for hz in (4, 61, 100, True, 5.5, '10', None):
            with self.subTest(hz=hz), self.assertRaises(ValueError):
                Settings.parse({'sections_hz': hz})

    def test_color_delta_defaults_bounds_and_persistence(self):
        self.assertEqual(Settings.parse({}).color_delta, 50)
        for value in (0, 50, 100):
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'settings.json'
                atomic_json(path, asdict(Settings.parse({'color_delta': value})))
                self.assertEqual(read_settings(path).color_delta, value)
        for value in (-1, 101, True, 50.5, '50', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Settings.parse({'color_delta': value})

    def test_saved_legacy_mode_migrates_without_restoring_removed_controls(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.json'
            atomic_json(path, dict(behavior='auto', quiet_seconds=30, scene='ember', brightness=61))
            migrated = read_settings(path)
            self.assertEqual(migrated.behavior, 'sound')
            self.assertEqual(migrated.color_source, 'spectrum')
            self.assertEqual((migrated.scene, migrated.brightness), ('ember', 61))
            self.assertNotIn('quiet_seconds', asdict(migrated))
            self.assertEqual(SettingsWatcher(path, Settings()).reload(), migrated)

    def test_rejects_unsafe_and_mistyped_values(self):
        for values in ({'brightness': -1}, {'brightness': 256}, {'brightness': True},
                       {'quiet_seconds': float('nan')}, {'threshold': 0},
                       {'white': -1}, {'white': 101}, {'white': True}, {'white': 50.5},
                       {'color_source': 'bad'}, {'scene': 'strobe'}, {'behavior': 'unknown'}, {'pin': 18}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                Settings.parse(values)

    def test_frequency_style_defaults_and_validation(self):
        self.assertEqual(Settings.parse({}).frequency_style, 'flow')
        for style in ('punch', 'warble', 'sections'):
            self.assertEqual(Settings.parse({'frequency_style': style}).frequency_style, style)
        with self.assertRaises(ValueError):
            Settings.parse({'frequency_style': 'strobe'})
        self.assertEqual(Settings.parse({}).punch, 50)
        for value in (0, 50, 100):
            self.assertEqual(Settings.parse({'punch': value}).punch, value)
        for value in (-1, 101, True, 50.5, '50'):
            with self.assertRaises(ValueError):
                Settings.parse({'punch': value})

    def test_custom_color_validation_and_old_config_defaults(self):
        self.assertEqual(Settings.parse({}).color, '#ff9646')
        self.assertEqual(Settings.parse({}).white, 50)
        self.assertEqual(Settings.parse({'color': '#ABCDEF'}).color, '#abcdef')
        for value in ('red', '#fff', '#gg0000', '#00000000', 123, None):
            with self.subTest(color=value), self.assertRaises(ValueError):
                Settings.parse({'color': value})

    def test_legacy_spectrum_migrates_and_new_modes_validate(self):
        migrated = Settings.parse({'scene': 'spectrum'})
        self.assertEqual((migrated.scene, migrated.color_source), ('rainbow', 'spectrum'))
        self.assertFalse(hasattr(migrated, 'quiet_seconds'))
        with self.assertRaises(ValueError):
            Settings.parse({'behavior': 'auto'})
        self.assertEqual(Settings.parse({'behavior': 'sound'}).behavior, 'sound')

    def test_bad_update_keeps_last_good_and_recovers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.json'
            original = Settings(scene='aurora')
            atomic_json(path, asdict(original))
            watcher = SettingsWatcher(path, original)
            self.assertEqual(watcher.reload(), original)
            path.write_text('{broken')
            self.assertEqual(watcher.reload(), original)
            self.assertIsNotNone(watcher.error)
            atomic_json(path, asdict(Settings(scene='workshop', brightness=100)))
            self.assertEqual(watcher.reload().scene, 'workshop')
            self.assertIsNone(watcher.error)

    def test_missing_then_restored_identical_config_clears_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.json'
            atomic_json(path, asdict(Settings()))
            watcher = SettingsWatcher(path, Settings())
            watcher.reload()
            path.unlink()
            watcher.reload()
            self.assertIsNotNone(watcher.error)
            atomic_json(path, asdict(Settings()))
            watcher.reload()
            self.assertIsNone(watcher.error)

    def test_atomic_write_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.json'
            expected = Settings(brightness=128, threshold=.01)
            atomic_json(path, asdict(expected))
            self.assertEqual(read_settings(path), expected)
            self.assertEqual(list(Path(directory).iterdir()), [path])
