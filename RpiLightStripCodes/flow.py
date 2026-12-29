"""A continuous spectrum with a speed limit on how fast the colors travel."""
import colorsys
import math
from itertools import accumulate

from spectrum import PUNCH_HUES

# Maximum travel in percent of the strip per second, independent of render Hz.
MIN_SPEED, DEFAULT_SPEED, MAX_SPEED = 5, 16, 28
BAND_COUNT = len(PUNCH_HUES)
EVEN = tuple(i / BAND_COUNT for i in range(1, BAND_COUNT))
HUE_STEPS = tuple(b - a for a, b in zip(PUNCH_HUES, PUNCH_HUES[1:]))
SOFTNESS = .17  # Width scale of each overlapping hue transition.


def boundaries(bands):
    """Let each band occupy a share of the strip, in frequency order."""
    # Compress peaks a little so quieter highs can keep some room next to bass.
    weights = [b ** .70 for b in bands]
    total = sum(weights)
    # Keep the five boundaries separated even for a pure tone. Allow the
    # outer transitions to move off the ends so a solo can fill the room.
    return [1.30 * (.83 * partial / total + .17 * anchor) - .15
            for partial, anchor in zip(accumulate(weights), EVEN)]


class Flow:
    def __init__(self, count):
        self.positions = [i / (count - 1) for i in range(count)] if count > 1 else [.5]
        self.edges = None
        self.velocity = [0.] * len(EVEN)
        self.target = None

    def update(self, dt, features, threshold=.003, speed=DEFAULT_SPEED):
        if not features or features['rms'] < threshold or not max(features['bands']):
            # Keep the last audible colors while the engine fades the gain.
            self.velocity = [0.] * len(EVEN)
            self.target = None
            return

        goals = boundaries(features['bands'])
        if self.edges is None:
            self.edges = goals.copy()
        if self.target is None:
            self.target = self.edges.copy()

        # Respond on the current FFT frame. Ease reversals, cap actual travel,
        # and discard excess time after a stall instead of jumping to catch up.
        dt = max(0., min(dt, 1 / 30))
        blend = 1 - math.exp(-dt / .030)
        limit = speed / 100
        for i, goal in enumerate(goals):
            self.target[i] += (goal - self.target[i]) * blend
            error = self.target[i] - self.edges[i]
            direction = math.tanh(error / (.17 * limit))
            self.velocity[i] += (direction - self.velocity[i]) * blend
            self.edges[i] += self.velocity[i] * limit * dt

    def frame(self):
        # Sum soft, ordered steps on the hue wheel. Every group keeps full
        # saturation and value. The engine applies silence and master gain once.
        if self.edges is None:
            self.edges = list(EVEN)
        pixels = []
        for x in self.positions:
            hue = PUNCH_HUES[0]
            for edge, step in zip(self.edges, HUE_STEPS):
                hue += .5 * step * (1 + math.tanh((x - edge) / SOFTNESS))
            r, g, b = colorsys.hsv_to_rgb(hue, 1., 1.)
            pixels.append((255 * r, 255 * g, 255 * b))
        return pixels
