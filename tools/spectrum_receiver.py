#!/usr/bin/env python3
"""Pipelined SSH features with expiring leases and a bounded 60 Hz timeline."""
import argparse
from collections import deque
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RpiLightStripCodes'))
from settings import atomic_json
from spectrum import PATH, validate, PLAYOUT_DELAY, FEATURE_INTERVAL
from stream_metrics import Rate

LEASE_TTL = .25


class Timeline:
    def __init__(self, now):
        self.frames = deque(maxlen=16)
        self.stream = None
        self.origin = 0.
        self.last_frame = -1
        self.rate = Rate(now)
        self.resyncs = 0
        self.offsets = deque(maxlen=240)
        self.delay = PLAYOUT_DELAY

    def schedule(self, now, frame, reset):
        """Estimate jitter in Pi time, without synchronizing the laptop clock.

        Each arrival minus its nominal audio time is an estimate of the
        stream origin plus transit. Follow the early edge, not the (possibly
        queued) first packet. A rare stall must not add permanent latency.
        """
        audio_time = frame * FEATURE_INTERVAL
        offset = now - audio_time
        if reset or not -.20 <= self.origin - offset <= .20:
            self.resyncs += int(not reset)
            self.frames.clear()
            self.offsets.clear()
            self.delay = PLAYOUT_DELAY
            self.origin = offset + self.delay
        self.offsets.append(offset)
        if len(self.offsets) >= 30:
            ordered = sorted(self.offsets)
            base = ordered[0]
            high = ordered[int(.97 * (len(ordered) - 1))]
            self.delay = min(5 * FEATURE_INTERVAL, max(FEATURE_INTERVAL, high - base + .004))
            # A bounded slew keeps timestamps increasing. Do not retime
            # frames that the LED engine might already have consumed.
            delta = base + self.delay - self.origin
            if abs(delta) > .002:
                self.origin += max(-.001 if len(ordered) < 180 else -.0005, min(.001, delta))
        return self.origin + audio_time

    def add(self, now, stream, frame, packet):
        if not packet['capture_active']:
            self.frames.clear()
            self.stream = None
        else:
            reset = self.stream != stream
            if not reset and frame <= self.last_frame:
                raise ValueError('Repeated or out-of-order audio frame')
            due = self.schedule(now, frame, reset)
            self.stream, self.last_frame = stream, frame
            self.frames.append([frame, due, packet | {'arrived_at': now}])
            self.rate.tick(now)
        return packet | dict(received_at=now, stream=self.stream,
            frames=list(self.frames), delivery_hz=self.rate.hz(now),
            buffer_ms=round(self.delay * 1000), resyncs=self.resyncs)


def receive(path=PATH):
    lease = 0
    previous_seq = 0
    leases = {0: time.monotonic()}
    timeline = Timeline(time.monotonic())
    print(json.dumps(dict(protocol=2, lease=0, seq=0, accepted=None)), flush=True)
    for line in iter(lambda: sys.stdin.buffer.readline(4097), b''):
        if len(line) > 4096 or not line.endswith(b'\n'):
            raise ValueError('Oversized feature packet')
        request = json.loads(line)
        if not isinstance(request, dict):
            raise ValueError('Expected feature message')
        seq, token = request.get('seq'), request.get('lease')
        frame, stream = request.get('frame'), request.get('stream')
        if type(seq) is not int or seq <= previous_seq or type(token) is not int:
            raise ValueError('Invalid streaming sequence or lease')
        if type(frame) is not int or not 0 <= frame <= 10**12 or not isinstance(stream, str) or len(stream) > 64:
            raise ValueError('Invalid audio timeline')
        previous_seq = seq
        packet = validate(request.get('features'))
        now = time.monotonic()
        accepted = token in leases and 0 <= now - leases[token] < LEASE_TTL
        if accepted:
            atomic_json(path, timeline.add(now, stream, frame, packet))
        lease += 1
        leases = {key: stamp for key, stamp in leases.items() if now - stamp < LEASE_TTL}
        leases[lease] = time.monotonic()
        while len(leases) > 64:
            leases.pop(next(iter(leases)))
        print(json.dumps(dict(protocol=2, lease=lease, seq=seq, accepted=accepted)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default=PATH)
    args = parser.parse_args()
    try:
        receive(args.output)
    except (BrokenPipeError, ConnectionError):
        pass
    except (OSError, ValueError, TypeError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
