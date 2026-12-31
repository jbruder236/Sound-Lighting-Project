"""Native sample cadence, pipelining, burst absorption and freshness bounds."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'RpiLightStripCodes')]
from spectral_analysis import waiting
from spectrum import SpectrumReader, PLAYOUT_DELAY, FEATURE_INTERVAL
from spectrum_receiver import Timeline
from stream_spectrum import Publisher
from settings import atomic_json
from stream_metrics import Rate

PACKET = waiting() | {'capture_active': True, 'rms': .1, 'bands': [1., 0., 0., 0., 0., 0.]}


class TimelineTests(unittest.TestCase):
    def test_wifi_bursts_play_sixty_distinct_frames_per_second(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.json'
            timeline = Timeline(0)
            reader = SpectrumReader(path)
            arrivals = []
            previous = 0
            for frame in range(180):
                delay = (0., .015, .045, .005, .065, .02)[frame % 6]
                arrival = max(previous, frame / 60 + delay)
                arrivals.append((arrival, frame))
                previous = arrival
            selected = []
            for tick in range(185):
                now = tick / 60 + .001
                while arrivals and arrivals[0][0] <= now:
                    _, frame = arrivals.pop(0)
                    atomic_json(path, timeline.add(now, 'music', frame, PACKET | {'centroid_hz': frame}))
                packet = reader.poll(now)
                if packet:
                    selected.append(packet['centroid_hz'])
            self.assertEqual(selected, list(range(180)))
            self.assertLessEqual(len(reader.frames), 16)
            self.assertEqual(timeline.resyncs, 0)

    def test_stable_link_sheds_initial_backlog_and_single_outlier(self):
        timeline = Timeline(0)
        previous = -1
        last_due = -1
        for i in range(600):
            # A delayed first packet, then one unusual 140 ms stall.
            lag = .09 if i == 0 else .14 if i == 300 else .003
            previous = max(previous, i / 60 + lag)
            data = timeline.add(previous, 'track', i, PACKET)
            due = data['frames'][-1][1]
            self.assertGreater(due, last_due)
            last_due = due
            if i in (241, 420, 599):
                self.assertEqual(data['buffer_ms'], 17)
                self.assertAlmostEqual(due - previous, FEATURE_INTERVAL, delta=.0021)
        self.assertEqual(timeline.resyncs, 0)

    def test_jitter_expands_and_releases_buffer_within_bounds(self):
        timeline = Timeline(0)
        previous = 0
        for i in range(1080):
            jitter = .063 if 360 <= i < 720 and i % 5 == 0 else 0
            previous = max(previous, i / 60 + jitter)
            data = timeline.add(previous, 'stream', i, PACKET)
            self.assertLessEqual(data['buffer_ms'], 84)
            if i in (359, 1079):
                self.assertEqual(data['buffer_ms'], 17)
            if i == 719:
                self.assertAlmostEqual(data['buffer_ms'], 67, delta=1)
        self.assertEqual(timeline.resyncs, 0)

    def test_frame_age_measures_selected_packet_not_newest_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.json'
            timeline, reader = Timeline(0), SpectrumReader(path)
            for i in range(5):
                data = timeline.add(i / 60, 'music', i, PACKET)
            atomic_json(path, data)
            reader.poll(.080)
            self.assertEqual(reader.last_applied, ('music', 0))
            self.assertEqual(reader.frame_age_ms, 80)
            reader.poll(1.)
            self.assertIsNone(reader.frame_age_ms)
            data['frames'][0][2]['arrived_at'] = 1.5
            atomic_json(path, data)
            self.assertIsNone(reader.poll(.081))
            self.assertIn('receipt time', reader.problem)

    def test_reader_can_see_new_data_on_consecutive_render_frames(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.json'
            reader = SpectrumReader(path)
            for frame in range(10):
                now = frame / 60
                atomic_json(path, PACKET | {'received_at': now, 'centroid_hz': frame})
                self.assertEqual(reader.poll(now)['centroid_hz'], frame)

    def test_outage_expires_frames_and_new_stream_resets_playback(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.json'
            timeline, reader = Timeline(0), SpectrumReader(path)
            atomic_json(path, timeline.add(0, 'first', 100, PACKET))
            self.assertIsNone(reader.poll(.05))
            self.assertTrue(reader.buffering)
            self.assertIsNotNone(reader.poll(.11))
            self.assertIsNone(reader.poll(1))
            atomic_json(path, timeline.add(2, 'second', 0, PACKET))
            self.assertIsNone(reader.poll(2.05))
            self.assertIsNotNone(reader.poll(2.11))
            self.assertEqual(reader.last_applied, ('second', 0))

    def test_long_gap_reanchors_instead_of_replaying_backlog(self):
        timeline = Timeline(0)
        timeline.add(0, 'music', 0, PACKET)
        data = timeline.add(1, 'music', 20, PACKET)
        self.assertEqual(len(data['frames']), 1)
        self.assertAlmostEqual(data['frames'][0][1], 1 + PLAYOUT_DELAY)
        self.assertEqual(data['resyncs'], 1)
        with self.assertRaises(ValueError):
            timeline.add(1.01, 'music', 20, PACKET)

    def test_rates_count_events_and_include_outages_in_the_window(self):
        rate = Rate(0)
        for tick in range(600):
            rate.tick((tick + 1) / 60)
        self.assertEqual(rate.hz(10), 60)
        self.assertEqual(rate.hz(15), 30)
        self.assertEqual(rate.hz(20), 0)


class PipeliningTests(unittest.IsolatedAsyncioTestCase):
    async def test_p95_excludes_old_replies_and_expires_when_silent(self):
        with tempfile.TemporaryDirectory() as folder:
            publisher = Publisher('rpi4', '/unused', 'unused')
            path = Path(folder) / 'health.json'
            now = time.monotonic()
            publisher.rtts.append((now - 11, 300))
            publisher.rtts.extend((now, ms) for ms in range(1, 22))

            async def heartbeat():
                task = asyncio.create_task(publisher.report(path))
                await asyncio.sleep(0)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                return json.loads(path.read_text())

            self.assertEqual((await heartbeat())['ssh_p95_ms'], 20)
            self.assertEqual(len(publisher.rtts), 21)
            with patch('stream_spectrum.time') as clock:
                clock.monotonic.return_value = now + 11
                self.assertNotIn('ssh_p95_ms', await heartbeat())
            self.assertFalse(publisher.rtts)

    async def test_receiver_accepts_a_burst_using_one_unexpired_lease(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'frames.json'
            process = await asyncio.create_subprocess_exec(sys.executable, str(ROOT / 'tools/spectrum_receiver.py'),
                '--output', str(path), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
            try:
                hello = json.loads(await asyncio.wait_for(process.stdout.readline(), 2))
                for frame in range(6):
                    message = dict(seq=frame + 1, lease=hello['lease'], stream='music', frame=frame, features=PACKET)
                    process.stdin.write((json.dumps(message) + '\n').encode())
                await process.stdin.drain()
                for _ in range(6):
                    reply = json.loads(await asyncio.wait_for(process.stdout.readline(), 2))
                    self.assertTrue(reply['accepted'])
                self.assertEqual([row[0] for row in json.loads(path.read_text())['frames']], list(range(6)))
            finally:
                process.stdin.close()
                await asyncio.wait_for(process.wait(), 2)

    async def test_sender_transmits_multiple_frames_before_any_acknowledgement(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / 'pipelined'
            publisher = Publisher('rpi4', '/unused', 'unused')
            publisher.command = [sys.executable, '-u', '-c',
                'import json, pathlib, sys, time\n'
                'print(json.dumps({"protocol": 2, "lease": 0}), flush=True)\n'
                'packets = [json.loads(sys.stdin.readline()) for _ in range(6)]\n'
                'assert [p["seq"] for p in packets] == list(range(1, 7))\n'
                'pathlib.Path(sys.argv[1]).touch()\n'
                'for p in packets:\n'
                ' print(json.dumps({"protocol": 2, "lease": p["seq"], "seq": p["seq"], "accepted": True}), flush=True)\n'
                'time.sleep(10)\n', str(marker)]
            # Keep subprocess startup time out of the 33 ms audio deadline.
            clock = self.enterContext(patch('stream_spectrum.time'))
            clock.monotonic.return_value = now = time.monotonic()
            for frame in range(6):
                publisher.queue.put_nowait((now, 'music', frame, PACKET))
            task = asyncio.create_task(publisher.publish())
            try:
                async with asyncio.timeout(2):
                    while not marker.exists():
                        await asyncio.sleep(.01)
                self.assertEqual(publisher.health.data['reconnects'], 0)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_old_queued_analysis_is_dropped_before_transmission(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'features.json'
            publisher = Publisher('rpi4', '/unused', 'unused')
            publisher.command = [sys.executable, str(ROOT / 'tools/spectrum_receiver.py'), '--output', str(path)]
            clock = self.enterContext(patch('stream_spectrum.time'))
            clock.monotonic.return_value = now = time.monotonic()
            # A 50 ms frame passed the previous 100 ms cutoff.
            publisher.queue.put_nowait((now - .05, 'music', 1, PACKET))
            publisher.queue.put_nowait((now - .02, 'music', 2, PACKET))
            task = asyncio.create_task(publisher.publish())
            try:
                async with asyncio.timeout(2):
                    while not path.exists():
                        await asyncio.sleep(.02)
                data = json.loads(path.read_text())
                self.assertTrue(data['capture_active'])
                self.assertEqual([row[0] for row in data['frames']], [2])
                self.assertEqual(publisher.health.data['dropped'], 1)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
