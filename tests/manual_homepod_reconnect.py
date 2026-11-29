"""Exercise the actual rebuilt RAOP module against a receiver that drops sessions."""
import asyncio
import contextlib
import argparse
import os
from pathlib import Path
import socket
import tempfile


async def main(module_dir, fail_first_connect=False):
    records = 0
    bad_headers = []
    children = []
    sockets = []
    for _ in range(3):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(('127.0.0.1', 0))
        sockets.append(sock)
    audio_port, control_port, timing_port = [s.getsockname()[1] for s in sockets]
    sockets[-1].close()

    async def receive(reader, writer):
        nonlocal records
        try:
            while True:
                head = await reader.readuntil(b'\r\n\r\n')
                lines = head.decode().split('\r\n')
                method = lines[0].split()[0]
                headers = dict(line.split(': ', 1) for line in lines[1:] if ': ' in line)
                await reader.readexactly(int(headers.get('Content-Length', 0)))
                if method in ('OPTIONS', 'ANNOUNCE') and 'Session' in headers:
                    bad_headers.append(method)
                extra = ''
                if method == 'SETUP':
                    extra = (f'Session: test-{records}\r\nTransport: RTP/AVP/UDP;'
                             f'server_port={audio_port};control_port={control_port};timing_port=0\r\n')
                writer.write((f'RTSP/1.0 200 OK\r\nCSeq: {headers["CSeq"]}\r\n'
                              f'{extra}Content-Length: 0\r\n\r\n').encode())
                await writer.drain()
                if method == 'RECORD':
                    records += 1
                    print(f'Receiver accepted RECORD #{records}', flush=True)
                    if records <= 2:
                        await asyncio.sleep(.15)
                        writer.close()
                        break
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(receive, '127.0.0.1', 0)
    port = server.sockets[0].getsockname()[1]
    with tempfile.TemporaryDirectory(prefix='homepod-reconnect-test-') as tmp:
        config = Path(tmp) / 'test.conf'
        config.write_text('''context.properties = { core.daemon = false }
context.spa-libs = { audio.convert.* = audioconvert/libspa-audioconvert support.* = support/libspa-support }
context.modules = [
  { name = libpipewire-module-protocol-native }
  { name = libpipewire-module-client-node }
  { name = libpipewire-module-adapter }
  { name = libpipewire-module-raop-sink args = {
      raop.ip = "127.0.0.1"
      raop.port = PORT
      raop.timing.port = TIMING
      raop.reconnect.ms = 200
      node.name = "garage_reconnect_test"
      node.description = "Temporary reconnect test"
      raop.encryption.type = "none"
  } }
]
'''.replace('PORT', str(port)).replace('TIMING', str(timing_port)))
        env = dict(os.environ, PIPEWIRE_MODULE_DIR=str(module_dir.resolve()) + ':/usr/lib/pipewire-0.3', PIPEWIRE_DEBUG='2')
        if fail_first_connect:
            # Reproduce a synchronous network failure during initial format
            # negotiation, before PipeWire reports the stream as STREAMING.
            shim = Path(tmp) / 'fail-first-connect.c'
            shim.write_text('''#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <sys/socket.h>
#include <netinet/in.h>
static int failed;
int connect(int fd, const struct sockaddr *addr, socklen_t len) {
    int (*real_connect)(int,const struct sockaddr*,socklen_t) = dlsym(RTLD_NEXT,"connect");
    if (!failed && addr->sa_family == AF_INET &&
        ntohs(((const struct sockaddr_in*)addr)->sin_port) == PORT) {
        failed = 1;
        errno = ENETUNREACH;
        return -1;
    }
    return real_connect(fd,addr,len);
}
'''.replace('PORT', str(port)))
            compiler = await asyncio.create_subprocess_exec(
                'cc', '-shared', '-fPIC', str(shim), '-ldl', '-o', str(Path(tmp) / 'fail-first-connect.so'))
            assert await compiler.wait() == 0, 'Failed to build network failure simulator'
            env['LD_PRELOAD'] = str(Path(tmp) / 'fail-first-connect.so')
        log = open(Path(tmp) / 'pipewire.log', 'wb')
        try:
            worker = await asyncio.create_subprocess_exec('pipewire', '-c', str(config), env=env, stdout=log, stderr=log)
            children.append(worker)
            for _ in range(30):
                query = await asyncio.create_subprocess_exec('pactl', 'list', 'short', 'sinks', stdout=asyncio.subprocess.PIPE)
                out, _ = await query.communicate()
                if b'garage_reconnect_test' in out:
                    break
                await asyncio.sleep(.1)
            else:
                raise AssertionError('Test sink did not appear')
            player = await asyncio.create_subprocess_exec('pacat', '--playback', '--raw', '--rate=44100', '--channels=2', '--format=s16le', '--device=garage_reconnect_test', stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL, stderr=log)
            children.append(player)
            player.stdin.write(bytes(44100 * 4 * 4))
            await player.stdin.drain()
            await asyncio.sleep(3)
            assert records >= 3, f'Expected recovery after two drops; got {records} RECORD requests'
            assert not bad_headers, f'Stale Session header after reconnect: {bad_headers}'
            assert worker.returncode is None, 'Worker exited unexpectedly'
            print('PASS: ' + ('initial network failure and ' if fail_first_connect else '') +
                  'two forced disconnects recovered without recreating the sink or replaying stale Session headers.', flush=True)
        finally:
            for process in reversed(children):
                if process.returncode is None:
                    process.terminate()
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(process.wait(), 3)
                    if process.returncode is None:
                        process.kill()
                        await process.wait()
            log.close()
            if records < 3:
                print((Path(tmp) / 'pipewire.log').read_text())
    server.close()
    await server.wait_closed()
    for sock in sockets:
        sock.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module_dir', type=Path, help='Directory containing the rebuilt RAOP module')
    parser.add_argument('--fail-first-connect', action='store_true')
    args = parser.parse_args()
    asyncio.run(main(args.module_dir, args.fail_first_connect))
