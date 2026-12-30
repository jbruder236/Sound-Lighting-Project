"""A spatial, music-driven gradient with independent color and light envelopes."""
import colorsys
import math
from itertools import accumulate

from spectrum import PUNCH_HUES

DEFAULT_MOTION = 50
DEFAULT_PULSE = 50
BANDS = len(PUNCH_HUES)
HUE_STEPS = tuple(b - a for a, b in zip(PUNCH_HUES, PUNCH_HUES[1:]))


def approach(current, target, blend, limit):
    """Ease toward the target without exceeding the per-frame travel budget."""
    return current + limit * math.tanh((target - current) * blend / limit)


class Flow:
    def __init__(self, count):
        self.positions = [i / (count - 1) for i in range(count)] if count > 1 else [.5]
        self.bands = self.hues = None
        self.quiet = 0.
        self.levels = self.values = None

    def update(self, dt, features, threshold=.003, motion=DEFAULT_MOTION, pulse=DEFAULT_PULSE):
        if dt <= 0:
            return
        if not features or features['rms'] < threshold or not max(features['bands']):
            # Hold the displayed frame during gaps. After a pause, learn the
            # next track's spectral balance and level from its own first note.
            self.quiet += dt
            if self.quiet >= 1.8:
                self.bands = self.levels = None
            return
        self.quiet = 0.
        dt = min(dt, 1 / 30)
        total = sum(features['bands'])
        bands = [b / total for b in features['bands']]
        self._color(dt, bands, motion / 100)
        self._light(dt, bands, features['rms'], pulse / 100)

    def _color(self, dt, bands, motion):
        # Compare each band to the last few seconds. A high note can open
        # up the cool end even in a bass-heavy mix. The floor keeps very
        # small traces of a normally absent band from taking over.
        if self.bands is None:
            self.bands = bands.copy()
            self.reference = bands.copy()
        follow = 1 - math.exp(-dt / (.035 + .32 * (1 - motion) ** 2))
        drift = 1 - math.exp(-dt / 3)
        weights = []
        for i, b in enumerate(bands):
            self.bands[i] += (b - self.bands[i]) * follow
            self.reference[i] += (b - self.reference[i]) * drift
            weights.append(self.bands[i] ** (1 + 1.4 * motion)
                           / (.04 + self.reference[i]) ** (.4 + 1.3 * motion))

        # A band owns its share of the gradient. Sample further inside it
        # at higher motion so strong colors can spread past either end.
        total = sum(weights)
        edges = [v / total for v in accumulate(weights[:-1])]
        span = .94 - .54 * motion
        goals = []
        for x in self.positions:
            u = .5 + (x - .5) * span
            hue = PUNCH_HUES[0]
            for edge, step in zip(edges, HUE_STEPS):
                hue += .5 * step * (1 + math.tanh((u - edge) / .15))
            goals.append(hue)
        if self.hues is None:
            self.hues = goals
        else:
            # Stay on the ordered red-to-magenta arc. Circular shortcuts
            # would split adjacent groups when their targets cross 180°.
            limit = dt * (15 + 45 * motion + 225 * motion ** 2) / 360
            blend = 1 - math.exp(-dt / (.05 + .60 * (1 - motion) ** 2))
            self.hues = [approach(a, b, blend, limit) for a, b in zip(self.hues, goals)]

    def _light(self, dt, bands, rms, pulse):
        # Log differences track musical dynamics independently of recording
        # level. Mix in local accents so a kick and a hi-hat light different
        # parts of the room even when the overall RMS stays the same.
        log_rms = math.log(rms)
        power = [log_rms + .5 * math.log(.05 + b) for b in bands]
        if self.levels is None:
            self.levels = power.copy()
        if self.values is None:
            self.values = [1 - .47 * pulse] * BANDS
        drift = 1 - math.exp(-dt / 1.8)
        attack = 1 - math.exp(-dt / .065)
        release = 1 - math.exp(-dt / .20)
        for i, level in enumerate(power):
            self.levels[i] += (level - self.levels[i]) * drift
            accent = math.tanh((1.2 + 1.2 * pulse) * (level - self.levels[i]))
            goal = 1 - .47 * pulse * (1 - accent)
            value = self.values[i]
            blend = attack if goal > value else release
            self.values[i] = approach(value, goal, blend, dt * (.7 + 2.6 * pulse))

    def frame(self):
        if self.hues is None:
            self.hues = [PUNCH_HUES[-1] * x for x in self.positions]
            self.values = [1.] * BANDS
        pixels = []
        for x, hue in zip(self.positions, self.hues):
            # Interpolate the six overlapping pools of light.
            u = x * (BANDS - 1)
            i = min(BANDS - 2, int(u))
            value = self.values[i] + (u - i) * (self.values[i + 1] - self.values[i])
            pixels.append(colorsys.hsv_to_rgb(hue, 1., 255 * value))
        return pixels
