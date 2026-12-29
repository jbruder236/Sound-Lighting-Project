"""Validated, atomic settings shared by the light engine and CLI."""
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile
from flow import MIN_SPEED, DEFAULT_SPEED, MAX_SPEED
from sections import MIN_HZ, MAX_HZ, DEFAULT_HZ
from sequences import ColorCombo, DEFAULT_COMBOS, MAX_COMBOS, MAX_SEQUENCE_SPEED

VERSION = '1.2.0-dev'
CONFIG_PATH = '/etc/sound-lighting.json'
STATUS_PATH = '/run/sound-lighting/status.json'
SCENES = ('rainbow', 'spectrum', 'aurora', 'sunset', 'ocean', 'ember', 'candy', 'workshop', 'custom', 'sequence')


@dataclass(frozen=True)
class Settings:
    scene: str = 'rainbow'
    brightness: int = 255
    behavior: str = 'idle'
    threshold: float = 0.003
    color: str = '#ff9646'
    white: int = 50
    color_source: str = 'palette'
    frequency_style: str = 'flow'
    punch: int = 50
    color_delta: int = 50
    sections_hz: int = DEFAULT_HZ
    combos: tuple[ColorCombo, ...] = DEFAULT_COMBOS
    combo: str = DEFAULT_COMBOS[0].name
    sequence_speed: float = 0.
    flow_speed: int = DEFAULT_SPEED

    @property
    def selected_combo(self):
        return next(combo for combo in self.combos if combo.name == self.combo)

    @classmethod
    def parse(cls, values):
        if not isinstance(values, dict):
            raise ValueError('Settings must be a JSON object')
        unknown = set(values) - set(asdict(cls()))
        if unknown:
            raise ValueError('Unknown settings: ' + ', '.join(sorted(unknown)))
        merged = asdict(cls()) | values
        combos = merged['combos']
        if not isinstance(combos, (list, tuple)) or not 1 <= len(combos) <= MAX_COMBOS:
            raise ValueError(f'Save 1–{MAX_COMBOS} color combos')
        merged['combos'] = tuple(ColorCombo.parse(combo) for combo in combos)
        names = [combo.name for combo in merged['combos']]
        if len(set(name.casefold() for name in names)) != len(names):
            raise ValueError('Each combo needs a unique name')
        if merged['combo'] not in names:
            raise ValueError('Choose a saved color combo')
        speed = merged['sequence_speed']
        if type(speed) not in (int, float) or not math.isfinite(speed) or not 0 <= speed <= MAX_SEQUENCE_SPEED:
            raise ValueError(f'sequence_speed must be a finite number from 0 to {MAX_SEQUENCE_SPEED} groups per second')
        if merged['scene'] not in SCENES:
            raise ValueError('scene must be one of: ' + ', '.join(SCENES))
        if merged['scene'] == 'spectrum':
            merged.update(scene='rainbow', color_source='spectrum')
        if merged['color_source'] not in ('palette', 'spectrum'):
            raise ValueError('color_source must be palette or spectrum')
        if merged['frequency_style'] not in ('flow', 'warble', 'punch', 'sections'):
            raise ValueError('frequency_style must be flow, warble, punch, or sections')
        if type(merged['flow_speed']) is not int or not MIN_SPEED <= merged['flow_speed'] <= MAX_SPEED:
            raise ValueError(f'flow_speed must be an integer from {MIN_SPEED} to {MAX_SPEED}')
        if type(merged['punch']) is not int or not 0 <= merged['punch'] <= 100:
            raise ValueError('punch must be an integer from 0 to 100')
        if type(merged['color_delta']) is not int or not 0 <= merged['color_delta'] <= 100:
            raise ValueError('color_delta must be an integer from 0 to 100')
        if type(merged['sections_hz']) is not int or not MIN_HZ <= merged['sections_hz'] <= MAX_HZ:
            raise ValueError(f'sections_hz must be an integer from {MIN_HZ} to {MAX_HZ}')
        color = merged['color']
        if (not isinstance(color, str) or len(color) != 7 or color[0] != '#'
                or any(c not in '0123456789abcdefABCDEF' for c in color[1:])):
            raise ValueError('color must be a six-digit hex color, e.g. #ff9646')
        merged['color'] = color.lower()
        if merged['behavior'] not in ('idle', 'sound'):
            raise ValueError('behavior must be idle (standby) or sound')
        if merged['behavior'] == 'sound':
            merged['color_source'] = 'spectrum'
        if type(merged['brightness']) is not int or not 0 <= merged['brightness'] <= 255:
            raise ValueError('brightness must be an integer from 0 to 255')
        if type(merged['white']) is not int or not 0 <= merged['white'] <= 100:
            raise ValueError('white must be an integer from 0 (warm) to 100 (cool)')
        for key, low, high in [('threshold', 0.000001, 1)]:
            value = merged[key]
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ValueError(f'{key} must be a finite number from {low} to {high}')
        return cls(**merged)


def saved_settings(raw):
    values = json.loads(raw)
    # File migration only: obsolete settings never enter the mode engine.
    if isinstance(values, dict):
        values.pop('quiet_seconds', None)
        if values.get('behavior') == 'auto':
            values['behavior'] = 'sound'
    return Settings.parse(values)


def read_settings(path):
    return saved_settings(Path(path).read_text())


def atomic_json(path, values):
    """Readers see either the old complete document or the new complete document."""
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as output:
            json.dump(values, output, indent=2, allow_nan=False)
            output.write('\n')
            output.flush()
            os.fchmod(output.fileno(), 0o644)
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class SettingsWatcher:
    def __init__(self, path, initial):
        self.path = Path(path) if path else None
        self.current = initial
        self.seen = None
        self.error = None

    def reload(self):
        if self.path is None:
            return self.current
        try:
            raw = self.path.read_text()
            if raw == self.seen and self.error is None:
                return self.current
            self.seen = raw
            candidate = saved_settings(raw)
        except (OSError, ValueError) as error:
            message = str(error)
            if message != self.error:
                print(f'Settings rejected; retaining last good settings: {message}', flush=True)
            self.error = message
            return self.current
        self.error = None
        if candidate != self.current:
            self.current = candidate
            print(f'Settings applied: {candidate.scene}, brightness {candidate.brightness}/255, {candidate.behavior}.', flush=True)
        return self.current
