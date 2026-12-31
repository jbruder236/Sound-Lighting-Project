"""Fault attribution must distinguish independent paths and expire cached claims."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'RpiLightStripCodes')]
from connection_health import health_lines, music_fault
from publisher_health import PublisherHealth, PublisherStatus, collect_stderr
from remote_backend import RemoteBackend
from settings import atomic_json
from spectrum import SpectrumReader


class HealthTests(unittest.TestCase):
    def test_sections_can_use_laptop_signal_without_bluetooth_audio(self):
        data = dict(frequency_style='sections', behavior='sound',
                    reaction_source='spectrum', spectrum='receiving', audio='waiting')
        self.assertIsNone(music_fault(data))
        data.update(reaction_source='bluetooth', spectrum='waiting')
        self.assertIn('FFT feed missing', music_fault(data))

    def test_receiver_distinguishes_missing_invalid_expired_capture_and_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'spectrum.json'
            reader = SpectrumReader(path)
            self.assertIn('No FFT packet file', reader.status(10)['spectrum_reason'])
            path.write_text('{bad')
            self.assertIn('invalid', reader.status(11)['spectrum_reason'])
            packet = dict(version=1, capture_active=False, bands=[0.] * 6,
                          rms=0., centroid_hz=0., fft_ms=.2, ssh_rtt_ms=10., received_at=12.)
            atomic_json(path, packet)
            self.assertIn('Laptop capture is waiting', reader.status(12.1)['spectrum_reason'])
            expired = reader.status(13)
            self.assertIn('expired', expired['spectrum_reason'])
            self.assertEqual(expired['spectrum_age_ms'], 1000)
            atomic_json(path, packet | {'capture_active': True, 'received_at': 14.})
            silent = reader.status(14.1)
            self.assertEqual(silent['spectrum'], 'receiving')
            self.assertIn('below analysis threshold', silent['spectrum_reason'])

    def test_local_heartbeat_expires_and_checks_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'publisher.json'
            reader = PublisherStatus('pi', '/repo', path)
            self.assertFalse(reader.read(1)['fresh'])
            health = PublisherHealth('pi', '/repo', 'garage_dual')
            atomic_json(path, health.snapshot() | {'updated_at': 10.})
            self.assertTrue(reader.read(10.1)['fresh'])
            self.assertIn('stopped', reader.read(12.1)['problem'])
            self.assertIn('different Pi', PublisherStatus('another', '/repo', path).read(10.1)['problem'])
            path.write_text('{bad')
            self.assertIn('Cannot read', reader.read(13)['problem'])

    def test_faults_name_capture_sender_receiver_and_unknown_bluetooth(self):
        publisher = dict(fresh=True, capture='receiving', capture_at=10.,
                         transport='receiving', ack_at=10., target='garage_dual')
        data = dict(stale=False, control_connected=True, spectrum='receiving',
                    publisher=publisher, audio='receiving', audio_graph={'routed': ['Laptop']})
        self.assertIsNone(music_fault(data, 10.1))
        self.assertIn('Laptop audio capture unavailable', music_fault(data | {'publisher': publisher | {'capture': 'retrying'}}, 10.1))
        self.assertIsNone(music_fault(data, 10.4))  # Healthy 5 Hz heartbeat/read delay.
        self.assertIn('no fresh PCM', music_fault(data, 10.7))
        broken = data | {'publisher': publisher | {'transport': 'retrying', 'transport_error': 'Permission denied'}}
        self.assertIn('Permission denied', music_fault(broken, 10.1))
        self.assertIn('routed to lighting_audio', health_lines(broken, 10.1))
        offline = data | {'control_connected': False}
        self.assertIn('receipt unknown', music_fault(offline, 10.1))
        self.assertIn('Bluetooth audio: unknown', health_lines(offline, 10.1))
        self.assertNotIn('routed to lighting_audio', health_lines(offline, 10.1))
        self.assertIn('file unreadable', music_fault(data | {'spectrum': 'waiting', 'spectrum_reason': 'file unreadable'}, 10.1))

    def test_cached_remote_fft_expires_before_ssh_is_declared_offline(self):
        backend = RemoteBackend('pi')
        backend.connected = True
        backend.received = 10.
        backend.data = dict(stale=False, spectrum='receiving', spectrum_age_ms=100)
        with patch('remote_backend.time.monotonic', return_value=11.), patch.object(backend.publisher, 'read', return_value={}):
            status = backend.status()
        self.assertTrue(status['control_connected'])
        self.assertEqual(status['spectrum'], 'waiting')
        self.assertEqual(status['spectrum_age_ms'], 1100)
        self.assertEqual(backend.data['spectrum_age_ms'], 100)


class StderrTests(unittest.IsolatedAsyncioTestCase):
    async def test_stderr_is_drained_and_bounded(self):
        reader = asyncio.StreamReader()
        reader.feed_data(b'x' * 10000 + b'Permission denied')
        reader.feed_eof()
        tail = bytearray()
        await collect_stderr(reader, tail)
        self.assertEqual(len(tail), 2048)
        self.assertTrue(tail.endswith(b'Permission denied'))
