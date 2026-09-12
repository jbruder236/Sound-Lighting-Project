#!/usr/bin/env python3
"""Analyze the laptop sink monitor and send latest features over one SSH session."""
import argparse
import asyncio
import json
from pathlib import Path
import re
import shlex
import signal
import time

import numpy as np
from spectral_analysis import Analyzer, RATE, WINDOW, INTERVAL, waiting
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
            '--latency-msec=20', '--rate=' + str(RATE), '--channels=1', '--format=s16le',
            '--client-name=Sound Lighting Spectrum']
        self.pcm = bytearray()
        self.updated = 0.
        self.analyzer = Analyzer()
        self.health = PublisherHealth(host, repo, target)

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
                while True:
                    chunk = await asyncio.wait_for(process.stdout.readexactly(1024), 3)
                    self.pcm.extend(chunk)
                    del self.pcm[:-WINDOW * 2]
                    self.updated = time.monotonic()
                    self.health.data.update(capture='receiving', capture_at=self.updated)
            except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError) as error:
                self.health.data.update(capture='retrying', capture_retry_at=time.monotonic() + 5)
                self.health.data['capture_retries'] += 1
                self.health.fault('capture', error_detail(error, 'Laptop audio capture', tail))
            finally:
                self.updated = 0.
                self.pcm.clear()
                await reap(process)
                if stderr_task:
                    stderr_task.cancel()
                    await asyncio.gather(stderr_task, return_exceptions=True)
            await asyncio.sleep(5)

    def features(self):
        if time.monotonic() - self.updated > .15 or len(self.pcm) < WINDOW * 2:
            return waiting()
        samples = np.frombuffer(bytes(self.pcm), dtype='<i2').astype(float) / 32768
        packet = self.analyzer.analyze(samples)
        self.health.data.update(fft_at=time.monotonic(), fft_ms=packet['fft_ms'], rms=packet['rms'])
        return packet

    async def publish(self):
        while True:
            process = None
            stderr_task = None
            tail = bytearray()
            phase = 'SSH connection / Pi receiver startup'
            try:
                self.health.data['transport'] = 'connecting'
                process = await asyncio.create_subprocess_exec(*self.command,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE, limit=4096)
                stderr_task = asyncio.create_task(collect_stderr(process.stderr, tail))
                reply = json.loads(await asyncio.wait_for(process.stdout.readline(), 5))
                rtt = 0.
                print('Spectrum SSH connected', flush=True)
                while True:
                    start = time.monotonic()
                    phase = 'Laptop FFT analysis'
                    packet = self.features()
                    packet['ssh_rtt_ms'] = round(rtt, 2)
                    sent = time.monotonic()
                    phase = 'FFT packet send'
                    process.stdin.write((json.dumps({'seq': reply['seq'], 'features': packet},
                                                    allow_nan=False) + '\n').encode())
                    await asyncio.wait_for(process.stdin.drain(), .5)
                    phase = 'Pi FFT acknowledgement'
                    # Allow a delayed acknowledgement to deliver the next
                    # challenge. The receiver still rejects packets older than
                    # .5s and the Pi expires features after .75s.
                    reply = json.loads(await asyncio.wait_for(process.stdout.readline(), .9))
                    rtt = (time.monotonic() - sent) * 1000
                    self.health.data.update(ssh_rtt_ms=round(rtt, 2), reply_at=time.monotonic())
                    if reply.get('accepted') is not True:
                        # This reply already supplies a fresh challenge; sample
                        # current audio instead of disconnecting for five seconds.
                        self.health.data['rejected'] += 1
                        if self.health.data['transport'] != 'delayed':
                            self.health.fault('transport', 'Pi rejected a delayed FFT packet; sampling fresh audio on the same SSH link')
                        self.health.data['transport'] = 'delayed'
                        continue
                    self.health.data.update(transport='receiving', ack_at=time.monotonic())
                    self.health.data['accepted'] += 1
                    # No packet queue: sample again only after acknowledging this write.
                    await asyncio.sleep(max(0., INTERVAL - (time.monotonic() - start)))
            except (OSError, ValueError, KeyError, asyncio.TimeoutError) as error:
                self.health.data.update(transport='retrying', retry_at=time.monotonic() + 5)
                self.health.data['reconnects'] += 1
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
            await asyncio.gather(*tasks)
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
