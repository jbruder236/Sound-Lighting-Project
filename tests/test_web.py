"""Real HTTP/WebSocket contract tests with an isolated, persistent demo backend."""
import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
try:
    from aiohttp.test_utils import TestClient, TestServer
except ModuleNotFoundError as exc:
    if exc.name != 'aiohttp':
        raise
    TestClient = None
else:
    from web_server import create_app, STUDIO
    from web_demo import DemoBackend

HEADERS = {'X-Lighting-Client': 'studio'}

if TestClient:
    class ControllableDemo(DemoBackend):
        connected = True
        starts = 0

        @property
        def controls_available(self):
            return self.connected and super().controls_available

        def status(self):
            return super().status() | {'control_connected': self.connected, 'stale': not self.connected}

        async def run(self):
            self.starts += 1
            await asyncio.Event().wait()


@unittest.skipUnless(TestClient, 'Install requirements-web.txt to test the optional studio')
class WebTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.backend = ControllableDemo(Path(self.folder.name) / 'demo.json')
        self.client = TestClient(TestServer(create_app(self.backend)))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        self.folder.cleanup()

    async def state(self):
        response = await self.client.get('/api/state')
        self.assertEqual(response.status, 200)
        return await response.json()

    async def patch(self, changes, expected=None, headers=None):
        if expected is None:
            current = (await self.state())['settings']
            expected = {key: current.get(key) for key in changes}
        return await self.client.patch('/api/settings', json={'changes': changes, 'expected': expected},
                                       headers=HEADERS if headers is None else headers)

    async def test_static_assets_are_offline_and_allowlisted(self):
        for route in ('/', '/app.js', '/style.css', '/favicon.svg',
                      '/garage.js', '/workshop.js', '/lighting.js', '/model.js', '/street.js',
                      '/bikes.js', '/details.js', '/spectrum-display.js',
                      '/vendor/three.module.min.js', '/vendor/three.core.min.js'):
            response = await self.client.get(route)
            self.assertEqual(response.status, 200)
            self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])
        for route in ('/garage.webp', '/tools/web_server.py', '/AGENTS.md', '/.git/config', '/missing'):
            self.assertEqual((await self.client.get(route)).status, 404)

    async def test_valid_write_preserves_other_fields_and_survives_restart(self):
        before = (await self.state())['settings']
        response = await self.patch({'brightness': 0})
        self.assertEqual(response.status, 200)
        after = (await response.json())['settings']
        self.assertEqual(after, before | {'brightness': 0})
        fresh = DemoBackend(self.backend.config)
        self.assertEqual(fresh.settings().brightness, 0)
        self.assertEqual(len(fresh.status()['strip_preview']), 100)
        self.assertEqual(set(fresh.status()['strip_preview']), {'#000000'})

    async def test_first_flow_frame_applies_pulse_even_on_same_clock_tick(self):
        with patch('web_demo.time') as clock:
            clock.monotonic.return_value = self.backend.started
            self.backend.status()
            self.backend.save(behavior='sound', frequency_style='flow', flow_pulse=100)
            colors = self.backend.status()['strip_preview']
        self.assertEqual(len(colors), 100)
        self.assertTrue(all(0 < max(bytes.fromhex(c[1:])) < 178 for c in colors))

    async def test_flow_controls_are_independent_and_persist_for_the_next_session(self):
        response = await self.patch({'behavior': 'sound', 'frequency_style': 'flow',
                                     'flow_motion': 90, 'flow_pulse': 15})
        self.assertEqual(response.status, 200)
        snapshot = await response.json()
        self.assertEqual(snapshot['status']['flow_motion'], 90)
        self.assertEqual(snapshot['status']['flow_pulse'], 15)
        self.assertEqual(snapshot['settings']['brightness'], 178)
        self.assertEqual(snapshot['settings']['punch'], 50)
        colors = snapshot['status']['strip_preview']
        self.assertEqual(len(colors), 100)
        self.assertGreater(len(set(colors)), 1)
        self.assertTrue(all(0 < max(bytes.fromhex(c[1:])) < 178 for c in colors))
        saved = DemoBackend(self.backend.config).settings()
        self.assertEqual((saved.flow_motion, saved.flow_pulse), (90, 15))
        response = await self.patch({'flow_pulse': 0})
        self.assertEqual((await response.json())['settings']['flow_motion'], 90)

    async def test_preset_and_scroll_speed_are_persistent_shared_state(self):
        snapshot = await self.state()
        preset = snapshot['combo_presets'][0]
        self.assertEqual(preset['id'], 'neon-ants')
        self.assertEqual(preset['combo']['colors'], [
            {'color': '#540d6e', 'leds': 1}, {'color': '#3bceac', 'leds': 1},
            {'color': '#ee4266', 'leds': 1}])
        original = snapshot['settings']['combos']
        response = await self.patch({'combos': original + [preset['combo']], 'combo': 'Neon ants',
                                     'scene': 'sequence', 'sequence_speed': 2.75})
        self.assertEqual(response.status, 200)
        fresh = DemoBackend(self.backend.config)
        self.assertEqual(fresh.settings().sequence_speed, 2.75)
        self.assertEqual((await self.state())['settings']['combos'][:-1], original)
        self.assertEqual((await self.patch({'sequence_speed': 0})).status, 200)
        self.assertEqual((await self.state())['settings']['sequence_speed'], 0)

    async def test_two_views_receive_one_shared_acknowledged_change(self):
        first = await self.client.ws_connect('/api/live')
        second = await self.client.ws_connect('/api/live')
        await first.receive_json(timeout=2)
        await second.receive_json(timeout=2)
        response = await self.patch({'behavior': 'sound', 'frequency_style': 'sections', 'sections_hz': 60})
        self.assertEqual(response.status, 200)
        reply = await response.json()
        async def changed(ws):
            async with asyncio.timeout(3):
                while True:
                    message = await ws.receive_json()
                    if message['settings']['sections_hz'] == 60:
                        return message
        a, b = await asyncio.gather(changed(first), changed(second))
        self.assertEqual(a['settings'], b['settings'])
        self.assertEqual(a['settings'], reply['settings'])
        self.assertEqual(a['instance'], b['instance'])
        self.assertEqual(a['clients'], 2)
        await first.close()
        await second.close()
        # Closing every browser does not close or reset the service/backend.
        await asyncio.sleep(.05)
        snapshot = await self.state()
        self.assertEqual(snapshot['settings']['sections_hz'], 60)
        self.assertEqual(snapshot['clients'], 0)
        self.assertEqual(self.backend.starts, 1)

    async def test_same_field_conflict_is_rejected_without_clobbering(self):
        before = (await self.state())['settings']['brightness']
        responses = await asyncio.gather(
            self.patch({'brightness': 10}, {'brightness': before}),
            self.patch({'brightness': 20}, {'brightness': before}))
        self.assertEqual(sorted(r.status for r in responses), [200, 409])
        state = await self.state()
        self.assertIn(state['settings']['brightness'], (10, 20))

    async def test_disjoint_edits_do_not_conflict(self):
        before = (await self.state())['settings']
        self.assertEqual((await self.patch({'brightness': 77})).status, 200)
        self.assertEqual((await self.patch({'white': 82}, {'white': before['white']})).status, 200)
        self.assertEqual((await self.state())['settings']['brightness'], 77)

    async def test_combo_library_uses_optimistic_concurrency(self):
        before = (await self.state())['settings']
        combos = before['combos'] + [{'name': 'Night drive', 'colors': [{'color': '#bb4488', 'leds': 13}, {'color': '#000000', 'leds': 2}]}]
        change = {'combos': combos, 'combo': 'Night drive', 'scene': 'sequence'}
        expected = {key: before[key] for key in change}
        self.assertEqual((await self.patch(change, expected)).status, 200)
        self.assertEqual((await self.patch(change, expected)).status, 409)
        colors = self.backend.status()['strip_preview']
        self.assertEqual(colors[13:15], ['#000000', '#000000'])

    async def test_invalid_changes_never_reach_persistence(self):
        before = self.backend.config.read_text()
        for changes in ({'brightness': -1}, {'brightness': True}, {'brightness': 256},
                        {'scene': 'missing'}, {'scene': []}, {'color': '<script>'},
                        {'flow_motion': -1}, {'flow_pulse': 101}, {'flow_speed': 28}, {'sections_hz': 4}, {'frequency_style': 'bogus'},
                        {'sequence_speed': 12.1}, {'sequence_speed': True},
                        {'combos': []}, {'command': 'shutdown'}):
            self.assertEqual((await self.patch(changes)).status, 400, changes)
            self.assertEqual(self.backend.config.read_text(), before)

    async def test_readonly_and_offline_changes_are_never_replayed(self):
        self.backend.readonly = True
        self.assertFalse((await self.state())['controls'])
        self.assertEqual((await self.patch({'brightness': 0})).status, 503)
        self.backend.readonly = False
        self.assertNotEqual((await self.state())['settings']['brightness'], 0)
        self.backend.connected = False
        self.assertFalse((await self.state())['controls'])
        self.assertTrue((await self.state())['status']['stale'])
        self.assertEqual((await self.patch({'brightness': 0})).status, 503)
        self.backend.connected = True
        self.assertNotEqual((await self.state())['settings']['brightness'], 0)

    async def test_invalid_config_pauses_controls_without_default_overwrite(self):
        self.backend.config.write_text('broken')
        state = await self.state()
        self.assertFalse(state['controls'])
        self.assertIsNone(state['settings'])
        self.assertIsNotNone(state['error'])
        response = await self.patch({'brightness': 0}, {'brightness': 178})
        self.assertEqual(response.status, 503)
        self.assertEqual(self.backend.config.read_text(), 'broken')

    async def test_rebinding_cross_origin_and_simple_posts_are_blocked(self):
        before = self.backend.config.read_text()
        for headers in ({'Host': 'attacker.example'}, {'Origin': 'https://attacker.example'},
                        {'Origin': 'null'}, {'Sec-Fetch-Site': 'cross-site'}):
            response = await self.client.get('/api/state', headers=headers)
            self.assertEqual(response.status, 403)
        response = await self.patch({'brightness': 0}, headers={})
        self.assertEqual(response.status, 415)
        response = await self.client.patch('/api/settings', data='{}', headers=HEADERS)
        self.assertEqual(response.status, 415)
        self.assertEqual(self.backend.config.read_text(), before)

    async def test_request_schema_and_body_limit(self):
        for data in ([], {'changes': {}}, {'changes': {'brightness': 1}, 'expected': {}},
                     {'changes': {'brightness': 1}, 'expected': {'brightness': 178}, 'extra': True}):
            response = await self.client.patch('/api/settings', json=data, headers=HEADERS)
            self.assertEqual(response.status, 400)
        response = await self.client.patch('/api/settings', data='x' * 131073,
                                           headers=HEADERS | {'Content-Type': 'application/json'})
        self.assertEqual(response.status, 413)

    async def test_outbound_backlog_is_bounded(self):
        studio = self.client.server.app[STUDIO]
        queue = asyncio.Queue(maxsize=1)
        key = object()
        studio.clients[key] = queue
        try:
            for n in range(100):
                studio.broadcast({'seq': n})
            self.assertEqual(queue.qsize(), 1)
            self.assertEqual((await queue.get())['seq'], 99)
        finally:
            studio.clients.pop(key)


class InstallerTests(unittest.TestCase):
    def test_service_quoting_and_no_led_service_dependencies(self):
        from install_web import service_text
        unit = service_text('/tmp/a b/python', Path('/tmp/repo $cash%path'), 'rpi4', '/home/pi/Lighting', 8765)
        self.assertIn('"/tmp/a b/python"', unit)
        self.assertIn('$$cash%%path', unit)
        self.assertIn('WantedBy=default.target', unit)
        self.assertNotIn('addy-bluetooth.service', unit)
        self.assertNotIn('sudo', unit)
