"""Sample a smooth musical color contour and carry it down each strip."""
from collections import deque
import colorsys
import math

from spectrum import PUNCH_HUES

MIN_HZ, MAX_HZ, DEFAULT_HZ = 5, 60, 10
COLOR_TAU = .55
HUE_SPEED = .20  # Turns per second; independent of the sample/transport rate.
SONG_TAU = 30.  # Recent audible music, exponentially weighted in seconds.
BLACK = (0, 0, 0)
COLORS = tuple(tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, 1, 1))
               for h in PUNCH_HUES)


def hue_delta(start, end):
    """Take the short path around the color wheel, including the red seam."""
    return (end - start + .5) % 1 - .5


def blend_hue(start, end, amount):
    return (start + hue_delta(start, end) * amount) % 1


class SongColor:
    """Expand a narrow musical palette around its own slowly learned center."""
    def __init__(self):
        self.center = None
        self.variance = 0.
        self.audible_seconds = 0.

    def normalize(self, hue, dt):
        if self.center is None:
            self.center = hue
            return hue
        # Short-path differences keep red/magenta one neighborhood. The
        # variance follows that moving center, without storing FFT history.
        alpha = -math.expm1(-dt / SONG_TAU)
        delta = hue_delta(self.center, hue)
        self.center = (self.center + alpha * delta) % 1
        self.variance = (1 - alpha) * (self.variance + alpha * delta * delta)
        self.audible_seconds = min(60., self.audible_seconds + dt)

        # Aim for a useful range, with at most 3x contrast. Ease it in during
        # startup; wide-ranging songs naturally need little or no expansion.
        spread = math.sqrt(max(self.variance, .02 ** 2))
        contrast = max(0., min(2., .06 / spread - 1))
        contrast *= -math.expm1(-self.audible_seconds / 5.)
        delta = hue_delta(self.center, hue)
        # Only expand nearby colors. A big musical palette change keeps its
        # own color instead of being flung across the wheel; the added shift
        # is bounded to about 35 degrees even at maximum contrast.
        extra = contrast * delta * math.exp(-.5 * (delta / .08) ** 2)
        return (hue + extra) % 1


class Sections:
    def __init__(self, now, span=100, hz=DEFAULT_HZ):
        self.history = deque(maxlen=span)
        self.hz = hz
        self.next_sample = now
        self.updated = now
        self.hue = None
        self.base_hue = None
        self.phase = 0.
        self.song_color = SongColor()

    def update(self, now, features, threshold=.003, hz=DEFAULT_HZ):
        """Ease the live hue every frame, then sample it at the selected rate."""
        elapsed = max(0, now - self.updated)
        dt = min(.25, elapsed)
        previous = self.hue
        if features and features['rms'] >= threshold and max(features['bands']) > 0:
            # Let bands share the color instead of switching to a new winner.
            weights = [b ** 1.5 for b in features['bands']]
            rgb = [sum(w * color[k] for w, color in zip(weights, COLORS))
                   for k in range(3)]
            target, saturation, _ = colorsys.rgb_to_hsv(*rgb)
            if saturation >= .15:
                # Near-neutral mixtures have an unstable hue; hold the last
                # useful direction and leave the song reference untouched.
                if self.base_hue is None:
                    self.base_hue = target
                else:
                    change = hue_delta(self.base_hue, target) * (1 - math.exp(-dt / COLOR_TAU))
                    limit = HUE_SPEED * dt
                    self.base_hue = (self.base_hue + max(-limit, min(limit, change))) % 1
                # Learn the contour the eye sees, rather than the much wider
                # frame-to-frame FFT jitter removed by the existing filter.
                target = self.song_color.normalize(self.base_hue, dt)
                if self.hue is None:
                    self.hue = target
                else:
                    # Expansion must still obey the same visible speed limit.
                    limit = HUE_SPEED * dt
                    change = hue_delta(self.hue, target)
                    self.hue = (self.hue + max(-limit, min(limit, change))) % 1

        if self.hue is not None:
            if previous is None:
                # Seed the strip with its first color. Silence/packet gaps keep
                # this contour; the engine handles the shared brightness fade.
                self.history.extend([self.hue] * self.history.maxlen)
                self.next_sample = now + 1 / self.hz
            elif now + 1e-9 >= self.next_sample:
                period = 1 / self.hz
                steps = max(1, math.floor((now - self.next_sample + 1e-9) / period) + 1)
                # Fill skipped render ticks from the filtered color trajectory,
                # with bounded work even after a long pause. Never add black gaps.
                for step in range(max(0, steps - self.history.maxlen), steps):
                    stamp = self.next_sample + step * period
                    fraction = min(1., max(0., (stamp - self.updated) / max(elapsed, 1e-9)))
                    self.history.appendleft(blend_hue(previous, self.hue, fraction))
                self.next_sample += steps * period
            self.phase = min(1., max(0., 1 - (self.next_sample - now) * self.hz))

        if hz != self.hz:
            # Preserve the position between blocks when changing speed.
            self.hz = hz
            self.next_sample = now + (1 - self.phase) / hz
        self.updated = now

    def frame(self, count, span, gain):
        """Blend between neighboring samples for continuous native-block motion."""
        if not self.history:
            return [BLACK] * count
        hues = list(self.history)
        colors = []
        for i in range(span):
            hue = self.hue if i == 0 else blend_hue(
                hues[min(i, len(hues) - 1)], hues[min(i - 1, len(hues) - 1)], self.phase)
            colors.append(tuple(round(c * 255) for c in colorsys.hsv_to_rgb(hue, 1, gain)))
        return [colors[i % span] for i in range(count)]
