"""Ten-second rolling timing statistics, without counting UI redraws as samples."""
from collections import deque
import math
import time


class TimingStats:
    LABELS = ('FFT compute', 'FFT SSH round trip', 'Pi FFT data age')

    def __init__(self, window=10.):
        self.window = window
        self.samples = {key: deque() for key in self.LABELS}
        self.seen = {}
        self.current = {}

    def update(self, data, now=None):
        now = time.monotonic() if now is None else now
        publisher = data.get('publisher')
        snapshot = data.get('control_snapshot_at', data.get('updated_at'))
        connected = data.get('control_connected', not data.get('stale', True))
        if publisher is not None:
            live = publisher.get('fresh', False)
            fft_live = live and now - publisher.get('fft_at', 0) < 1
            rtt_live = live and now - publisher.get('reply_at', 0) < 1
            fft = (publisher.get('fft_ms') if fft_live else None, (publisher.get('pid'), publisher.get('fft_at')))
            rtt = (publisher.get('ssh_rtt_ms') if rtt_live else None, (publisher.get('pid'), publisher.get('reply_at')))
        else:
            receiving = connected and data.get('spectrum') == 'receiving'
            fft = (data.get('spectrum_fft_ms') if receiving else None, snapshot)
            rtt = (data.get('spectrum_ssh_rtt_ms') if receiving else None, snapshot)
        age = (data.get('spectrum_age_ms') if connected else None, int(now * 5))
        for key, (value, token) in zip(self.LABELS, (fft, rtt, age)):
            valid = type(value) in (int, float) and math.isfinite(value) and value >= 0
            self.current[key] = value if valid else None
            if valid and token is not None and token != self.seen.get(key):
                self.samples[key].append((now, value))
                self.seen[key] = token
            while self.samples[key] and self.samples[key][0][0] <= now - self.window:
                self.samples[key].popleft()

    def rows(self):
        return [(key, self.current.get(key),
                 sum(value for _, value in self.samples[key]) / len(self.samples[key]) if self.samples[key] else None)
                for key in self.LABELS]
