#!/usr/bin/env python3
"""Install the persistent, loopback-only browser studio as a systemd user service."""
import argparse
from datetime import datetime
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from remote_backend import RemoteBackend


def unit_quote(value):
    """Quote one systemd argument, including specifier and environment literals."""
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'


def service_text(python, repo, host, pi_repo, port):
    command = [python, repo / 'tools/web_server.py', '--host', host, '--repo', pi_repo, '--port', str(port)]
    return ('[Unit]\nDescription=Sound Lighting Studio - shared browser backend\n'
            'After=network.target\n\n[Service]\nType=simple\n'
            'ExecStart=' + ' '.join(unit_quote(part) for part in command) + '\n'
            'Restart=on-failure\nRestartSec=3\nTimeoutStopSec=12\n'
            'NoNewPrivileges=true\nUMask=0077\n\n[Install]\nWantedBy=default.target\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='rpi4')
    parser.add_argument('--repo', default='/home/pi/Sound-Lighting-Project', help='Checkout on the Pi')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    try:
        RemoteBackend(args.host, args.repo)
    except ValueError as error:
        parser.error(str(error))
    if not 1 <= args.port <= 65535:
        parser.error('port must be 1–65535')
    if any(c in args.repo for c in '\n\r\0'):
        parser.error('Use a single-line Pi checkout path')
    if not shutil.which('systemctl'):
        parser.error('This installer requires a Linux systemd user session')
    # Check before creating files. No sudo and no changes to the LED/audio services.
    subprocess.run(['systemctl', '--user', 'show-environment'], check=True, stdout=subprocess.DEVNULL)
    repo = Path(__file__).resolve().parents[1]
    home = Path.home()
    env = home / '.local/share/sound-lighting/web-venv'
    subprocess.run([sys.executable, '-m', 'venv', str(env)], check=True)
    subprocess.run([str(env / 'bin/python'), '-m', 'pip', 'install', '-r', str(repo / 'requirements-web.txt')], check=True)
    unit = home / '.config/systemd/user/sound-lighting-web.service'
    launcher = home / '.local/bin/sound-lighting-web'
    desktop = home / '.local/share/applications/org.soundlighting.Studio.desktop'
    icon = home / '.local/share/icons/hicolor/scalable/apps/sound-lighting-studio.svg'
    backup = home / '.local/state/sound-lighting/web-install-backup' / datetime.now().strftime('%Y%m%d-%H%M%S')
    for path in (unit, launcher, desktop, icon):
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            backup.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup / path.name)
    unit.write_text(service_text(env / 'bin/python', repo, args.host, args.repo, args.port))
    url = f'http://127.0.0.1:{args.port}'
    browser = next((shutil.which(name) for name in ('google-chrome-stable', 'google-chrome', 'chromium', 'chromium-browser') if shutil.which(name)), None)
    open_command = [browser, '--app=' + url] if browser else ['xdg-open', url]
    launcher.write_text('#!/bin/sh\nset -eu\nsystemctl --user start sound-lighting-web.service\nexec ' + shlex.join(open_command) + '\n')
    launcher.chmod(0o755)
    escaped = str(launcher).replace('\\', '\\\\').replace('"', '\\"').replace('`', '\\`').replace('$', '\\$').replace('%', '%%')
    desktop.write_text('[Desktop Entry]\nType=Application\nVersion=1.0\nName=Sound Lighting Studio\n'
                       'Comment=A browser studio for the atmosphere\n'
                       f'Exec="{escaped}"\nIcon=sound-lighting-studio\nTerminal=false\n'
                       'Categories=AudioVideo;\nKeywords=Garage;LED;Sound;Lighting;Studio;\n')
    shutil.copy2(repo / 'web/favicon.svg', icon)
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', '--user', 'enable', 'sound-lighting-web.service'], check=True)
    subprocess.run(['systemctl', '--user', 'restart', 'sound-lighting-web.service'], check=True)
    subprocess.run(['systemctl', '--user', 'is-active', '--quiet', 'sound-lighting-web.service'], check=True)
    if shutil.which('update-desktop-database'):
        subprocess.run(['update-desktop-database', str(desktop.parent)], check=True)
    print(f'Studio is running at {url}. Open Sound Lighting Studio or run sound-lighting-web.')
    print('It starts with your user session and remains running when browser windows close.')
    print('The existing TUI, FFT publisher, Pi engine, and wiring are unchanged.')


if __name__ == '__main__':
    main()
