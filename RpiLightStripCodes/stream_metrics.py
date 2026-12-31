"""Bounded, event-based rates; UI polling does not determine the measurement."""
from collections import deque


class Rate:
    def __init__(self, now, window=10.):
        self.started, self.window = now, window
        self.events = deque(maxlen=4096)

    def tick(self, now):
        self.events.append(now)

    def hz(self, now):
        while self.events and self.events[0] <= now - self.window:
            self.events.popleft()
        span = min(self.window, now - self.started)
        return round(len(self.events) / span, 2) if span >= .5 else None
