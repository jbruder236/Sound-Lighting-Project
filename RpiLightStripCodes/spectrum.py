"""Small, validated spectral feature packets; no FFT runs in the LED process."""
import json
import math
from pathlib import Path
from stream_metrics import Rate

PATH = '/run/sound-lighting/spectrum.json'
BANDS = ('bass', 'body', 'mids', 'lead', 'air', 'shine')
EDGES = (40, 160, 400, 1000, 2500, 6000, 12000)
HUES = (0.07, 0.02, 0.94, 0.77, 0.62, 0.49)
PUNCH_HUES = (0.0, 0.10, 0.32, 0.50, 0.66, 0.87)
TTL = .75
FEATURE_INTERVAL = 1 / 60
PLAYOUT_DELAY = 4 * FEATURE_INTERVAL + .004  # Initial fill, then follow measured jitter.


def validate(packet):
    if not isinstance(packet, dict) or packet.get('version') != 1:
        raise ValueError('Expected spectrum protocol 1')
    bands = packet.get('bands')
    if not isinstance(bands, list) or len(bands) != len(BANDS):
        raise ValueError('Expected six frequency bands')
    def number(value, high):
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= high:
            raise ValueError('Invalid spectrum value')
        return value
    bands = [number(v, 1) for v in bands]
    if type(packet.get('capture_active')) is not bool:
        raise ValueError('Expected capture state')
    return dict(version=1, bands=bands, capture_active=packet['capture_active'],
                rms=number(packet.get('rms'), 1),
                centroid_hz=number(packet.get('centroid_hz'), 24000),
                fft_ms=number(packet.get('fft_ms'), 1000),
                ssh_rtt_ms=number(packet.get('ssh_rtt_ms'), 1000))


class SpectrumReader:
    def __init__(self, path=PATH):
        self.path = Path(path)
        self.checked_at = None
        self.signature = None
        self.packet = None
        self.received = None
        self.frames = []
        self.stream = None
        self.applied = None
        self.last_applied = None
        self.delivery_hz = None
        self.resyncs = self.buffer_ms = 0
        self.buffering = False
        self.frame_age_ms = None
        self.problem = 'No FFT packet received yet'

    def poll(self, now):
        if self.applied is None:
            self.applied = Rate(now)
        # Read every render frame; repeated status calls on the same frame are
        # free. Atomic replacements change the inode even if timestamps collide.
        if now != self.checked_at:
            self.checked_at = now
            try:
                stat = self.path.stat()
                signature = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
                if signature != self.signature:
                    with self.path.open('rb') as source:
                        raw = source.read(32769)
                    if len(raw) > 32768:
                        raise ValueError('Oversized spectrum file')
                    data = json.loads(raw)
                    received = data['received_at']
                    if type(received) not in (int, float) or not math.isfinite(received):
                        raise ValueError('Invalid receipt time')
                    packet = validate(data)
                    frames = data.get('frames', [])
                    if not isinstance(frames, list) or len(frames) > 16:
                        raise ValueError('Invalid FFT timeline')
                    checked = []
                    for item in frames:
                        if (not isinstance(item, list) or len(item) != 3 or type(item[0]) is not int
                                or item[0] < 0 or type(item[1]) not in (int, float) or not math.isfinite(item[1])):
                            raise ValueError('Invalid timed FFT frame')
                        if checked and (item[0] <= checked[-1][0] or item[1] <= checked[-1][1]):
                            raise ValueError('FFT timeline is not increasing')
                        features = validate(item[2])
                        arrival = item[2].get('arrived_at')
                        if arrival is not None and (type(arrival) not in (int, float)
                                or not math.isfinite(arrival) or not 0 <= arrival <= received):
                            raise ValueError('Invalid frame receipt time')
                        checked.append((item[0], item[1], features, arrival))
                    self.packet, self.received, self.frames = packet, received, checked
                    self.stream = data.get('stream')
                    self.delivery_hz = data.get('delivery_hz')
                    self.buffer_ms, self.resyncs = data.get('buffer_ms', 0), data.get('resyncs', 0)
                    self.signature = signature
                self.problem = None
            except FileNotFoundError:
                self.packet, self.received, self.signature, self.frames = None, None, None, []
                self.problem = 'No FFT packet file on Pi — publisher has not delivered features'
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.packet, self.received, self.signature, self.frames = None, None, None, []
                self.problem = f'Pi FFT file unreadable or invalid: {error}'
        self.buffering = False
        self.frame_age_ms = None
        fresh = self.received is not None and 0 <= now - self.received < TTL
        if not fresh or not self.packet['capture_active']:
            return None
        packet, identity = self.packet, self.received
        if self.frames:
            due = [frame for frame in self.frames if frame[1] <= now + 1e-9]
            if not due:
                self.buffering = True
                return None
            frame, stamp, packet, arrival = due[-1]
            if now - stamp >= TTL:
                return None
            identity = (self.stream, frame)
            if arrival is not None:
                self.frame_age_ms = round((now - arrival) * 1000, 2)
        if identity != self.last_applied:
            self.applied.tick(now)
            self.last_applied = identity
        return packet

    def status(self, now):
        packet = self.poll(now)
        age = now - self.received if self.received is not None else None
        reason = (self.problem if self.problem else
                  'Pi FFT timestamp is from a different boot or clock' if age < 0 else
                  f'Pi FFT feed expired — last packet {age:.1f}s ago' if age >= TTL else
                  'Laptop capture is waiting — SSH packets reach Pi, but contain no audio' if not self.packet['capture_active'] else
                  'Buffering native 60 Hz audio frames' if self.buffering else
                  'Audio captured; below analysis threshold or no energy in 40 Hz–12 kHz' if packet and not max(packet['bands']) else
                  'Fresh FFT features received' if packet else 'Waiting for a fresh timed FFT frame')
        return {'spectrum': 'receiving' if packet else 'waiting',
                'spectrum_reason': reason,
                'spectrum_ttl_ms': round(TTL * 1000),
                'spectrum_bands': packet['bands'] if packet else [0.] * 6,
                'spectrum_band': BANDS[max(range(6), key=lambda i: packet['bands'][i])]
                    if packet and max(packet['bands']) > 0 else None,
                'spectrum_age_ms': round(age * 1000) if age is not None and age >= 0 else None,
                'spectrum_fft_ms': packet['fft_ms'] if packet else None,
                'spectrum_ssh_rtt_ms': packet['ssh_rtt_ms'] if packet else None,
                'spectrum_delivery_hz': self.delivery_hz if packet else None,
                'spectrum_buffer_ms': self.buffer_ms,
                'spectrum_resyncs': self.resyncs}
