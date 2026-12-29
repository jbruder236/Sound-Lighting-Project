#!/usr/bin/env python3
"""Analyze the laptop sink monitor and send latest features over one SSH session."""
import argparse
import asyncio
from collections import deque
import json
from pathlib import Path
import re
import shlex
import signal
import uuid
import time

from spectral_analysis import Analyzer, PCMWindows, RATE, INTERVAL, waiting
from stream_metrics import Rate
from settings import atomic_json
from publisher_health import PublisherHealth, collect_stderr, error_detail, status_path


async def reap(process):
    if process and process.returncode is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
        try:
            await asyncio.wait_for(process.wait(), 2)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()


class Publisher:
    def __init__(self, host, repo, target):
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.@-]*', host):
            raise ValueError('Use a hostname or SSH alias')
        self.command = ['ssh', '-T', '-oBatchMode=yes', '-oConnectTimeout=3',
                        '-oServerAliveInterval=2', '-oServerAliveCountMax=2', host,
                        'sudo -n /usr/bin/python3 -u ' + shlex.quote(repo + '/tools/spectrum_receiver.py')]
        # The combine sink exposes a reliable Pulse monitor even when direct
        # pw-record sink capture cannot link to its virtual node.
        self.capture_command = ['parec', '--device=' + target + '.monitor',
            '--latency-msec=5', '--rate=' + str(RATE), '--channels=1', '--format=s16le',
            '--client-name=Sound Lighting Spectrum']
        self.queue = asyncio.Queue(maxsize=8)
        self.fft_rate = Rate(time.monotonic())
        self.delivery_rate = Rate(time.monotonic())
        self.rtts = deque(maxlen=1024)
        self.updated = 0.
        self.analyzer = Analyzer()
        self.health = PublisherHealth(host, repo, target)
        self.health.data.update(analysis_hz=0., delivery_hz=0., analyzed=0, sent=0, dropped=0)

    async def capture(self):
        while True:
            process = None
            stderr_task = None
            tail = bytearray()
            try:
                self.health.data['capture'] = 'starting'
                process = await asyncio.create_subprocess_exec(*self.capture_command,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                stderr_task = asyncio.create_task(collect_stderr(process.stderr, tail))
                windows = PCMWindows()
                stream = uuid.uuid4().hex
                while True:
                    chunk = await asyncio.wait_for(process.stdout.readexactly(512), 3)
                    self.updated = time.monotonic()
                    self.health.data.update(capture='receiving', capture_at=self.updated)
                    for frame, samples in windows.feed(chunk):
                        packet = self.analyzer.analyze(samples)
                        stamp = time.monotonic()
                        self.fft_rate.tick(stamp)
                        self.health.data.update(fft_at=stamp, fft_ms=packet['fft_ms'], rms=packet['rms'])
                        self.health.data['analyzed'] += 1
                        if self.queue.full():
                            self.queue.get_nowait()
                            self.health.data['dropped'] += 1
                        self.queue.put_nowait((stamp, stream, frame, packet))
            except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as error:
                self.health.data.update(capture='retrying', capture_retry_at=time.monotonic() + 5)
                self.health.data['capture_retries'] += 1
                self.health.fault('capture', error_detail(error, 'Laptop audio capture', tail))
            finally:
                self.updated = 0.
                while not self.queue.empty():
                    self.queue.get_nowait()
                await reap(process)
                if stderr_task:
                    stderr_task.cancel()
                    await asyncio.gather(stderr_task, return_exceptions=True)
            await asyncio.sleep(5)

    async def session(self, process):
        """Capture/analysis, writes and acknowledgements run independently."""
        hello = json.loads(await asyncio.wait_for(process.stdout.readline(), 5))
        if hello.get('protocol') != 2 or type(hello.get('lease')) is not int:
            raise ValueError('Update the Pi FFT receiver: streaming protocol 2 required')
        lease = hello['lease']
        pending = {}
        serial = 0

        async def send():
            nonlocal serial
            while True:
                try:
                    stamp, stream, frame, packet = await asyncio.wait_for(self.queue.get(), .2)
                    if time.monotonic() - stamp > 2 * INTERVAL:
                        self.health.data['dropped'] += 1
                        continue
                except asyncio.TimeoutError:
                    if time.monotonic() - self.updated <= .15:
                        continue
                    stamp, stream, frame, packet = time.monotonic(), '', 0, waiting()
                serial += 1
                packet = packet | {'ssh_rtt_ms': self.health.data.get('ssh_rtt_ms', 0.)}
                pending[serial] = (time.monotonic(), packet['capture_active'])
                while len(pending) > 64:
                    pending.pop(next(iter(pending)))
                message = dict(seq=serial, lease=lease, stream=stream, frame=frame, features=packet)
                process.stdin.write((json.dumps(message, separators=(',', ':'), allow_nan=False) + '\n').encode())
                await asyncio.wait_for(process.stdin.drain(), .5)
                self.health.data['sent'] += 1

        async def acknowledgements():
            nonlocal lease
            while True:
                reply = json.loads(await asyncio.wait_for(process.stdout.readline(), .9))
                if reply.get('protocol') != 2 or type(reply.get('lease')) is not int:
                    raise ValueError('Invalid streaming acknowledgement')
                lease = reply['lease']
                sent = pending.pop(reply.get('seq'), None)
                now = time.monotonic()
                if sent:
                    rtt = round((now - sent[0]) * 1000, 2)
                    self.rtts.append((now, rtt))
                    self.health.data.update(ssh_rtt_ms=rtt, reply_at=now)
                if reply.get('accepted') is True:
                    self.health.data.update(transport='receiving', ack_at=now)
                    self.health.data['accepted'] += 1
                    if sent and sent[1]:
                        self.delivery_rate.tick(now)
                else:
                    self.health.data['rejected'] += 1
                    if self.health.data['transport'] != 'delayed':
                        self.health.fault('transport', 'Pi rejected stale FFT data; fresh frames continue on the same SSH link')
                    self.health.data['transport'] = 'delayed'

        print('Spectrum SSH connected · native 60 Hz', flush=True)
        tasks = [asyncio.create_task(send()), asyncio.create_task(acknowledgements())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def publish(self):
        while True:
            process = stderr_task = None
            tail = bytearray()
            phase = 'SSH connection / Pi receiver startup'
            try:
                self.health.data['transport'] = 'connecting'
                process = await asyncio.create_subprocess_exec(*self.command,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE, limit=4096)
                stderr_task = asyncio.create_task(collect_stderr(process.stderr, tail))
                await self.session(process)
            except (OSError, ValueError, KeyError, TypeError, asyncio.TimeoutError) as error:
                self.health.data.update(transport='retrying', retry_at=time.monotonic() + 5)
                self.health.data['reconnects'] += 1
                if self.health.data.get('reply_at'):
                    phase = 'FFT streaming / Pi acknowledgement'
                self.health.fault('transport', error_detail(error, phase, tail))
            finally:
                await reap(process)
                if stderr_task:
                    stderr_task.cancel()
                    await asyncio.gather(stderr_task, return_exceptions=True)
            await asyncio.sleep(5)

    async def report(self, path):
        path = Path(path)
        last_error = None
        while True:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                now = time.monotonic()
                self.health.data.update(analysis_hz=self.fft_rate.hz(now), delivery_hz=self.delivery_rate.hz(now))
                while self.rtts and self.rtts[0][0] <= now - 10:
                    self.rtts.popleft()
                samples = sorted(ms for _, ms in self.rtts)
                if samples:
                    self.health.data['ssh_p95_ms'] = samples[int(.95 * (len(samples) - 1))]
                else:
                    self.health.data.pop('ssh_p95_ms', None)
                atomic_json(path, self.health.snapshot())
                last_error = None
            except OSError as error:
                if (type(error), error.errno) != last_error:
                    print(f'Publisher heartbeat write failed: {error}', flush=True)
                    last_error = (type(error), error.errno)
            await asyncio.sleep(.2)

    async def run(self, health_path=None):
        tasks = [asyncio.create_task(self.capture()), asyncio.create_task(self.publish())]
        if health_path is not None:
            tasks.append(asyncio.create_task(self.report(health_path)))
        try:
            # wait() leaves cancellation to the finally block. Cancelling
            # gather() and then its children again can interrupt a slower
            # subprocess cleanup when its sibling finishes first.
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='rpi4')
    parser.add_argument('--repo', default='/home/pi/Sound-Lighting-Project')
    parser.add_argument('--target', default='garage_dual')
    args = parser.parse_args()
    publisher = Publisher(args.host, args.repo, args.target)
    task = asyncio.create_task(publisher.run(status_path()))
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, task.cancel)
    try:
        await task
    except asyncio.CancelledError:
        pass


if __name__ == '__main__':
    asyncio.run(main())
