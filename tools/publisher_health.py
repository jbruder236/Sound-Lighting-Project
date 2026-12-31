"""Laptop-only publisher heartbeat, independent of the SSH path it diagnoses."""
from collections import deque
import json
import math
import os
from pathlib import Path
import time


def status_path():
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    if not runtime:
        runtime = f'/run/user/{os.getuid()}' if os.name == 'posix' else Path.home() / '.cache'
    return Path(runtime) / 'sound-lighting/publisher.json'


class PublisherHealth:
    def __init__(self, host, repo, target):
        self.data = dict(host=host, repo=repo, target=target, pid=os.getpid(),
                         capture='starting', transport='connecting', accepted=0,
                         rejected=0, reconnects=0, capture_retries=0)
        self.events = deque(maxlen=5)

    def fault(self, stage, detail):
        detail = ' '.join(str(detail).split())[-500:]
        self.data[stage + '_error'] = detail
        event = dict(at=time.time(), stage=stage, detail=detail)
        self.events.appendleft(event)
        print(f'{stage}: {detail}', flush=True)

    def snapshot(self):
        return self.data | {'version': 1, 'updated_at': time.monotonic(), 'events': list(self.events)}


class PublisherStatus:
    def __init__(self, host, repo, path=None):
        self.host, self.repo = host, repo
        self.path = Path(path) if path is not None else status_path()
        self.next_read = 0.
        self.cached = {}

    def read(self, now=None):
        now = time.monotonic() if now is None else now
        if now >= self.next_read:
            self.next_read = now + .2
            try:
                with self.path.open('rb') as source:
                    raw = source.read(16385)
                if len(raw) > 16384:
                    raise ValueError('Heartbeat too large')
                data = json.loads(raw)
                if not isinstance(data, dict) or data.get('version') != 1:
                    raise ValueError('Unsupported heartbeat')
                stamp = data.get('updated_at')
                if type(stamp) not in (int, float) or not math.isfinite(stamp):
                    raise ValueError('Invalid heartbeat time')
                for key in ('capture_at', 'fft_at', 'fft_ms', 'rms', 'ack_at', 'reply_at',
                            'ssh_rtt_ms', 'ssh_p95_ms', 'retry_at', 'capture_retry_at', 'accepted',
                            'rejected', 'reconnects', 'capture_retries'):
                    if key in data and (type(data[key]) not in (int, float) or not math.isfinite(data[key])):
                        raise ValueError(f'Invalid heartbeat field: {key}')
                for key in ('host', 'repo', 'target', 'capture', 'transport', 'capture_error', 'transport_error'):
                    if key in data and not isinstance(data[key], str):
                        raise ValueError(f'Invalid heartbeat field: {key}')
                events = data.get('events', [])
                if not isinstance(events, list) or len(events) > 5:
                    raise ValueError('Invalid fault history')
                for event in events:
                    if (not isinstance(event, dict) or type(event.get('at')) not in (int, float)
                            or not math.isfinite(event['at']) or not 0 <= event['at'] <= 1e10
                            or not isinstance(event.get('stage'), str) or not isinstance(event.get('detail'), str)):
                        raise ValueError('Invalid fault history entry')
                self.cached = data
            except FileNotFoundError:
                self.cached = {'problem': 'No publisher heartbeat — start or restart sound-lighting-spectrum.service'}
            except (OSError, ValueError, TypeError) as error:
                self.cached = {'problem': f'Cannot read publisher heartbeat: {error}'}
        data = self.cached.copy()
        if data.get('problem'):
            return data | {'fresh': False}
        if data.get('host') != self.host or data.get('repo') != self.repo:
            return data | {'fresh': False, 'problem': 'Publisher targets a different Pi or checkout; check spectrum.env'}
        age = now - data['updated_at']
        if not 0 <= age < 2:
            return data | {'fresh': False, 'problem': 'Publisher heartbeat stopped — service stopped or stalled; check its journal'}
        return data | {'fresh': True}


async def collect_stderr(reader, tail):
    """Drain stderr continuously, retaining only a bounded diagnostic tail."""
    while chunk := await reader.read(1024):
        tail.extend(chunk)
        del tail[:-2048]


def error_detail(error, phase, tail):
    detail = bytes(tail).decode(errors='replace').strip()
    if detail:
        return f'{phase}: {detail}'
    if isinstance(error, TimeoutError):
        if phase == 'Laptop audio capture':
            return 'Laptop audio capture timed out — no PCM data for 3s; check PipeWire and the monitor source'
        return f'{phase} timed out; IP/SSH delay or receiver stall (cause unconfirmed)'
    if isinstance(error, json.JSONDecodeError):
        return f'{phase}: receiver closed or returned invalid JSON'
    return f'{phase}: {str(error) or type(error).__name__}'
