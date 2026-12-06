"""Headless editor and full-resolution strip interactions; no hardware writes."""
from dataclasses import asdict
import importlib.util
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from dashboard_data import Backend
from settings import Settings, atomic_json
from sequences import sequence_colors

if importlib.util.find_spec('textual'):
    from dashboard import Dashboard, ColorPicker
    from sequence_editor import SequenceEditor
    from led_preview import LEDPreview
    from textual.widgets import Input, Select, Button
else:
    Dashboard = None


@unittest.skipIf(Dashboard is None, 'Optional Textual environment not installed')
class SequenceEditorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        config, status = [Path(self.folder.name) / name for name in ('settings.json', 'status.json')]
        atomic_json(config, asdict(Settings(scene='sequence')))
        atomic_json(status, dict(updated_at=time.time(), blocks_per_strip=100, strip_count=2,
                                 strip_preview=['#ff0000'] * 100 + ['#0000ff'] * 100))
        self.backend = Backend(config, status)
        async def audio(target):
            return {'error': 'Test fixture'}
        self.backend.audio = audio

    async def asyncTearDown(self):
        self.folder.cleanup()

    async def test_new_combo_count_lengths_preview_and_persistence(self):
        app = Dashboard(self.backend)
        async with app.run_test(size=(110, 44)) as pilot:
            await pilot.click('#new-combo')
            self.assertIsInstance(app.screen, SequenceEditor)
            editor = app.screen
            editor.query_one('#combo-name', Input).value = 'My bands'
            editor.query_one('#color-count', Input).value = '3'
            await pilot.pause()
            for i, (color, count) in enumerate([('#ff0000', 3), ('#0000ff', 2), ('#000000', 1)]):
                editor.query_one(f'#run-color-{i}', Input).value = color
                editor.query_one(f'#run-leds-{i}', Input).value = str(count)
            await pilot.pause()
            self.assertEqual(len(editor.query_one(LEDPreview).colors), 200)
            self.assertEqual(editor.query_one(LEDPreview).colors[:7], ['#ff0000'] * 3 + ['#0000ff'] * 2 + ['#000000', '#ff0000'])
            self.assertEqual(editor.query_one(LEDPreview).colors[:100], editor.query_one(LEDPreview).colors[100:])
            self.assertEqual(len(self.backend.settings().combos), 3)
            self.backend.save(brightness=42, threshold=.01)
            await pilot.click('#apply-sequence')
            await pilot.pause()
            settings = self.backend.settings()
            self.assertEqual((settings.scene, settings.combo), ('sequence', 'My bands'))
            self.assertEqual((settings.brightness, settings.threshold), (42, .01))
            self.assertEqual(len(settings.combos), 4)
            self.assertEqual(app.query_one('#combo', Select).value, 'My bands')
            app.query_one('#combo', Select).value = settings.combos[0].name
            await pilot.pause()
            self.assertEqual(self.backend.settings().combo, settings.combos[0].name)

    async def test_cancel_invalid_input_reorder_remove_and_nested_picker(self):
        original = self.backend.config.read_bytes()
        app = Dashboard(self.backend)
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.click('#edit-combo')
            editor = app.screen
            editor.query_one('#run-leds-0', Input).value = '0'
            await pilot.pause()
            self.assertTrue(editor.query_one('#apply-sequence', Button).disabled)
            self.assertFalse(editor.query_one(LEDPreview).colors)
            editor.query_one('#run-leds-0', Input).value = '7'
            await pilot.click('#run-down-0')
            await pilot.pause()
            self.assertEqual(editor.query_one('#run-leds-1', Input).value, '7')
            await pilot.click('#run-pick-0')
            self.assertIsInstance(app.screen, ColorPicker)
            app.screen.query_one('#hex', Input).value = '#123456'
            await pilot.click('#save-color')
            await pilot.pause()
            self.assertIs(app.screen, editor)
            self.assertEqual(editor.query_one('#run-color-0', Input).value, '#123456')
            await pilot.click('#run-remove-1')
            await pilot.pause()
            self.assertEqual(editor.count, 1)
            self.assertEqual(editor.query_one('#run-color-0', Input).value, '#123456')
            app.refresh_status()
            await pilot.press('escape')
            self.assertEqual(self.backend.config.read_bytes(), original)

    async def test_all_blocks_survive_resize_and_stale_output_clears(self):
        app = Dashboard(self.backend)
        async with app.run_test(size=(110, 44)) as pilot:
            preview = app.query_one('#standby-leds', LEDPreview)
            await pilot.pause()
            self.assertEqual(preview.render().plain.count('▆▆'), 200)
            await pilot.resize_terminal(54, 28)
            await pilot.pause()
            self.assertEqual(preview.render().plain.count('▆▆'), 200)
            self.assertIn('Strip 2', preview.render().plain)
            app.edit_combo()
            await pilot.pause()
            editor = app.screen
            self.assertEqual(editor.query_one(LEDPreview).render().plain.count('▆▆'), 200)
            editor.query_one('#color-count', Input).value = '32'
            await pilot.pause()
            self.assertEqual(len(editor.query('.sequence-row')), 32)
            self.assertLess(editor.query_one('#apply-sequence').region.bottom, 28)
            await pilot.press('escape')
            self.backend.status_path.unlink()
            app.refresh_status()
            self.assertFalse(preview.colors)

    async def test_readonly_and_same_combo_changed_while_editing(self):
        app = Dashboard(self.backend)
        async with app.run_test(size=(110, 44)) as pilot:
            await pilot.click('#edit-combo')
            editor = app.screen
            editor.query_one('#run-leds-0', Input).value = '4'
            await pilot.pause()
            combos = [asdict(combo) for combo in self.backend.settings().combos]
            combos[0]['colors'][0]['leds'] = 17
            self.backend.save(combos=combos)
            await pilot.click('#apply-sequence')
            await pilot.pause()
            self.assertEqual(self.backend.settings().selected_combo.colors[0].leds, 17)
            self.assertIn('changed while editing', str(app.query_one('#saved').render()))
            self.backend.readonly = True
            app.sync_controls()
            self.assertTrue(app.query_one('#edit-combo').disabled)
            app.edit_combo()
            self.assertNotIsInstance(app.screen, SequenceEditor)

    async def test_single_strip_contrast_and_easy_block_sizes(self):
        atomic_json(self.backend.status_path, dict(updated_at=time.time(), blocks_per_strip=100, strip_count=1,
                                                   strip_preview=['#30120d'] * 99 + ['#000000']))
        app = Dashboard(self.backend)
        async with app.run_test(size=(110, 44)) as pilot:
            await pilot.pause()
            preview = app.query_one('#standby-leds', LEDPreview)
            rendered = preview.render()
            self.assertEqual(rendered.plain.count('▆▆'), 99)
            self.assertEqual(rendered.plain.count('×'), 1)
            self.assertNotIn('Strip 2', rendered.plain)
            self.assertIn('#ff6045', [str(span.style) for span in rendered.spans])
            self.assertEqual(preview.colors[0], '#30120d')  # Boost only the screen.
            await pilot.click('#edit-combo')
            editor = app.screen
            await pilot.click('#run-more-0')
            self.assertEqual(editor.query_one('#run-leds-0', Input).value, '11')
            await pilot.click('#run-less-0')
            self.assertEqual(editor.query_one('#run-leds-0', Input).value, '10')
            editor.query_one('#all-block-size', Input).value = '3'
            await pilot.click('#set-all-blocks')
            self.assertEqual([run.leds for run in editor.valid_combo.colors], [3, 3])
            self.assertEqual(editor.query_one(LEDPreview).colors[:6], ['#ff2870'] * 3 + ['#00dcca'] * 3)
            editor.query_one('#all-block-size', Input).value = '0'
            await pilot.click('#set-all-blocks')
            self.assertEqual([run.leds for run in editor.valid_combo.colors], [3, 3])
            editor.query_one('#run-leds-0', Input).value = '1'
            await pilot.click('#run-less-0')
            self.assertEqual(editor.query_one('#run-leds-0', Input).value, '1')
            await pilot.resize_terminal(54, 28)
            await pilot.pause()
            self.assertLessEqual(editor.query_one('#run-remove-0').region.right,
                                 editor.query_one('#sequence-scroll').content_region.right)
            await pilot.click('#apply-sequence')
            await pilot.pause()
            self.assertEqual([run.leds for run in self.backend.settings().selected_combo.colors], [1, 3])

    def test_preview_boost_preserves_off_and_full_intensity_colors(self):
        from led_preview import preview_color
        self.assertEqual(preview_color('#000000'), '#000000')
        self.assertEqual(preview_color('#ff0080'), '#ff0080')
        self.assertEqual(preview_color('#100008'), '#ff0080')
        self.assertEqual(preview_color('#080808'), '#ffffff')
