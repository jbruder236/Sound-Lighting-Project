#!/usr/bin/env python3
"""Sound Lighting Studio: one persistent SSH backend, any number of browser views."""
import argparse
import asyncio
from dataclasses import asdict
import json
import logging
import os
from pathlib import Path
import uuid
from urllib.parse import urlsplit

from aiohttp import web

from playback_latency import playback_latency
from remote_backend import RemoteBackend
from timing_stats import TimingStats
from web_demo import DemoBackend
from sequences import NEON_ANTS, MAX_SEQUENCE_SPEED

ASSETS = Path(__file__).resolve().parents[1] / 'web'
STUDIO = web.AppKey('studio', object)


def plain(value):
    """JSON-normalize dataclass tuples for optimistic edit comparisons."""
    return json.loads(json.dumps(value, allow_nan=False))


class Studio:
    def __init__(self, backend):
        self.backend = backend
        self.instance = uuid.uuid4().hex
        self.sequence = 0
        self.clients = {}
        self.lock = asyncio.Lock()
        self.timings = TimingStats()
        self.playback = None
        self.tasks = []

    def snapshot(self):
        self.sequence += 1
        problem = None
        try:
            settings = plain(asdict(self.backend.settings()))
            status = self.backend.status()
            if getattr(self.backend, 'config_valid', True) is False:
                settings = None
        except (OSError, ValueError, TypeError) as error:
            settings, status, problem = None, {'stale': True}, str(error)
        self.timings.update(status)
        if self.playback is not None:
            status = status | {'playback': self.playback}
        return dict(instance=self.instance, seq=self.sequence, settings=settings,
                    status=status, timings=self.timings.rows(), clients=len(self.clients),
                    demo=bool(getattr(self.backend, 'demo', False)),
                    readonly=self.backend.readonly,
                    combo_presets=[{'id': 'neon-ants', 'combo': plain(asdict(NEON_ANTS)), 'speed': 3}],
                    max_sequence_speed=MAX_SEQUENCE_SPEED,
                    controls=bool(self.backend.controls_available and settings is not None),
                    host=getattr(self.backend, 'host', 'Pi'),
                    connection=self.backend.connection_text, error=problem)

    def broadcast(self, snapshot):
        for queue in self.clients.values():
            # A slow tab gets the latest frame, never an accumulating backlog.
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(snapshot)

    async def publish(self):
        while True:
            async with self.lock:
                self.broadcast(self.snapshot())
            await asyncio.sleep(.1)

    async def monitor_playback(self):
        # No PipeWire subprocess on the request path, in demo, or without clients.
        while True:
            self.playback = await asyncio.to_thread(playback_latency) if self.clients else None
            await asyncio.sleep(5 if self.clients else 1)

    async def lifecycle(self, app):
        if hasattr(self.backend, 'run'):
            self.tasks.append(asyncio.create_task(self.backend.run()))
        self.tasks.append(asyncio.create_task(self.publish()))
        if isinstance(self.backend, RemoteBackend):
            self.tasks.append(asyncio.create_task(self.monitor_playback()))
        try:
            yield
        finally:
            for task in self.tasks:
                task.cancel()
            await asyncio.gather(*self.tasks, return_exceptions=True)
            if hasattr(self.backend, 'close'):
                await self.backend.close()

    async def shutdown(self, app):
        await asyncio.gather(*(ws.close(code=1001, message=b'Studio restarting')
                               for ws in list(self.clients)))

    async def state(self, request):
        async with self.lock:
            return web.json_response(self.snapshot())

    async def save(self, request):
        if request.content_type != 'application/json' or request.headers.get('X-Lighting-Client') != 'studio':
            return web.json_response({'error': 'Expected a studio JSON request'}, status=415)
        try:
            data = await request.json()
            if not isinstance(data, dict) or set(data) != {'changes', 'expected'}:
                raise ValueError('Provide changes and their expected previous values')
            changes, expected = data['changes'], data['expected']
            if not isinstance(changes, dict) or not changes or not isinstance(expected, dict) or set(expected) != set(changes):
                raise ValueError('Expected values must match the changed fields')
            async with self.lock:
                current = self.snapshot()
                if not current['controls']:
                    return web.json_response({'error': 'Controls unavailable. Nothing was queued.',
                                              'state': current}, status=503)
                # Validate before comparison; unknown fields never reach SSH.
                from dashboard_data import Settings
                Settings.parse(current['settings'] | changes)
                if any(current['settings'][key] != value for key, value in expected.items()):
                    return web.json_response({'error': 'These controls changed in another window. Review the latest values and try again.',
                                              'state': current}, status=409)
                await self.backend.apply(**changes)
                updated = self.snapshot()
                self.broadcast(updated)
            return web.json_response(updated)
        except (ValueError, TypeError) as error:
            return web.json_response({'error': str(error)}, status=400)
        except (OSError, TimeoutError) as error:
            return web.json_response({'error': str(error) or 'Connection interrupted. Check live state before retrying.'}, status=503)

    async def stream(self, request):
        ws = web.WebSocketResponse(heartbeat=15, max_msg_size=1024)
        await ws.prepare(request)
        queue = asyncio.Queue(maxsize=1)
        self.clients[ws] = queue
        queue.put_nowait(self.snapshot())

        async def sender():
            while True:
                snapshot = await queue.get()
                await asyncio.wait_for(ws.send_json(snapshot), timeout=5)

        async def receiver():
            async for _ in ws:
                pass  # Writes use the validated, acknowledged HTTP endpoint.

        tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (ConnectionError, TimeoutError, RuntimeError):
            pass
        finally:
            self.clients.pop(ws, None)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await ws.close()
        return ws


@web.middleware
async def local_requests(request, handler):
    """Loopback + Host/Origin validation prevents drive-by writes and rebinding."""
    try:
        hostname = urlsplit('//' + request.host).hostname
    except ValueError:
        hostname = None
    if hostname not in ('localhost', '127.0.0.1', '::1'):
        raise web.HTTPForbidden(text='Open Studio through localhost')
    origin = request.headers.get('Origin')
    if (origin is not None and origin != f'{request.scheme}://{request.host}') or request.headers.get('Sec-Fetch-Site') == 'cross-site':
        raise web.HTTPForbidden(text='Cross-origin access is disabled')
    response = await handler(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
    return response


def create_app(backend):
    app = web.Application(middlewares=[local_requests], client_max_size=128 * 1024)
    studio = Studio(backend)
    app[STUDIO] = studio
    app.cleanup_ctx.append(studio.lifecycle)
    app.on_shutdown.append(studio.shutdown)
    app.router.add_get('/api/state', studio.state)
    app.router.add_patch('/api/settings', studio.save)
    app.router.add_get('/api/live', studio.stream)
    # Explicit allowlist; no directory traversal or access to repository files.
    for route, name in [('/', 'index.html'), ('/app.js', 'app.js'), ('/style.css', 'style.css'),
                        ('/favicon.svg', 'favicon.svg'), ('/garage.webp', 'garage.webp'),
                        ('/spectrum-display.js', 'spectrum-display.js'),
                        ('/model.js', 'model.js'), ('/lighting.js', 'lighting.js'),
                        ('/bikes.js', 'bikes.js'), ('/street.js', 'street.js'), ('/details.js', 'details.js'),
                        ('/garage.js', 'garage.js'), ('/workshop.js', 'workshop.js'),
                        ('/vendor/three.module.min.js', 'vendor/three.module.min.js'),
                        ('/vendor/three.core.min.js', 'vendor/three.core.min.js')]:
        async def asset(request, filename=name):
            return web.FileResponse(ASSETS / filename)
        app.router.add_get(route, asset)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='rpi4', help='Existing SSH alias for the Pi')
    parser.add_argument('--repo', default='/home/pi/Sound-Lighting-Project')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--bind', choices=['127.0.0.1', '::1'], default='127.0.0.1')
    parser.add_argument('--read-only', action='store_true')
    parser.add_argument('--demo', action='store_true', help='Simulated output; never connects to hardware')
    parser.add_argument('--demo-state', type=Path, default=Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'sound-lighting/web-demo.json')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be 1–65535')
    try:
        backend = DemoBackend(args.demo_state, args.read_only) if args.demo else RemoteBackend(args.host, args.repo, args.read_only)
    except ValueError as error:
        parser.error(str(error))
    logging.basicConfig(level=logging.INFO)
    web.run_app(create_app(backend), host=args.bind, port=args.port, access_log=None,
                shutdown_timeout=8)


if __name__ == '__main__':
    main()
