"""Saved color runs and their exact addressable-block layout, shared with the UI."""
from dataclasses import dataclass
import math

MAX_COLORS = 32
MAX_COMBOS = 32
MAX_BLOCKS = 2000
MAX_SEQUENCE_SPEED = 12


def hex_color(value):
    if (not isinstance(value, str) or len(value) != 7 or value[0] != '#'
            or any(c not in '0123456789abcdefABCDEF' for c in value[1:])):
        raise ValueError('Use a six-digit hex color, e.g. #ff9646')
    return value.lower()


@dataclass(frozen=True)
class ColorRun:
    color: str
    leds: int


@dataclass(frozen=True)
class ColorCombo:
    name: str
    colors: tuple[ColorRun, ...]

    @classmethod
    def parse(cls, value):
        if not isinstance(value, dict) or set(value) != {'name', 'colors'}:
            raise ValueError('A combo needs a name and colors')
        name = value['name']
        if (not isinstance(name, str) or not 1 <= len(name.strip()) <= 40
                or not name.isprintable()):
            raise ValueError('Combo name must be 1–40 printable characters')
        colors = value['colors']
        if not isinstance(colors, (list, tuple)) or not 1 <= len(colors) <= MAX_COLORS:
            raise ValueError(f'Choose 1–{MAX_COLORS} colors')
        runs = []
        for run in colors:
            if not isinstance(run, dict) or set(run) != {'color', 'leds'}:
                raise ValueError('Each color needs a hex color and LED block count')
            if type(run['leds']) is not int or not 1 <= run['leds'] <= MAX_BLOCKS:
                raise ValueError(f'LED blocks per color must be 1–{MAX_BLOCKS}')
            runs.append(ColorRun(hex_color(run['color']), run['leds']))
        return cls(name.strip(), tuple(runs))


DEFAULT_COMBOS = (
    ColorCombo('Rose & ice', (ColorRun('#ff2870', 10), ColorRun('#00dcca', 10))),
    ColorCombo('Sunset bands', (ColorRun('#ff6046', 8), ColorRun('#ffd040', 4), ColorRun('#8040ff', 8))),
    ColorCombo('RGB blocks', (ColorRun('#ff0000', 5), ColorRun('#00ff00', 5), ColorRun('#0000ff', 5))),
)

NEON_ANTS = ColorCombo('Neon ants', (
    ColorRun('#540d6e', 1), ColorRun('#3bceac', 1), ColorRun('#ee4266', 1),
))


class SequenceMotion:
    """Integrate speed without jumping phase when the speed changes or pauses."""
    def __init__(self, now):
        self.last = now
        self.phase = self.speed = 0.
        self.colors = None

    def update(self, now, combo, speed):
        if combo.colors != self.colors:
            self.phase = 0.
            self.colors = combo.colors
        else:
            period = sum(run.leds for run in combo.colors)
            self.phase = (self.phase + max(0., now - self.last) * self.speed) % period
        self.last, self.speed = now, speed
        return math.floor(self.phase)


def sequence_colors(combo, blocks_per_strip, strip_count=1, offset=0):
    """Shift the repeating pattern, not the truncated strip; each strip restarts."""
    pattern = [run.color for run in combo.colors for _ in range(run.leds)]
    offset = math.floor(offset) % len(pattern)
    strip = [pattern[(i - offset) % len(pattern)] for i in range(blocks_per_strip)]
    return strip * strip_count


def sequence_pixels(combo, blocks_per_strip, strip_count=1, gain=1., offset=0):
    return [tuple(round(int(color[i:i+2], 16) * gain) for i in (1, 3, 5))
            for color in sequence_colors(combo, blocks_per_strip, strip_count, offset)]
