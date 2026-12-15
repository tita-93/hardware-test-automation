"""
stability.py
Decides when a reading has settled. Better than a fixed dwell time: the
test moves on as soon as the value is really stable, and never too early.

Stable means, over the last `window_s` seconds:
  * every sample is within `tolerance` of the target, and
  * the spread (max minus min) is at most `max_spread`.
"""
from __future__ import annotations

from collections import deque
from typing import Deque, Optional, Tuple


class StabilityDetector:
    def __init__(self, target: float, tolerance: float, window_s: float,
                 max_spread: Optional[float] = None) -> None:
        if tolerance <= 0 or window_s <= 0:
            raise ValueError("tolerance and window_s must be positive")
        self.target = target
        self.tolerance = tolerance
        self.window_s = window_s
        self.max_spread = max_spread if max_spread is not None else tolerance
        self._samples: Deque[Tuple[float, float]] = deque()

    def reset(self, target: Optional[float] = None) -> None:
        if target is not None:
            self.target = target
        self._samples.clear()

    def add(self, t: float, value: float) -> bool:
        """Add a sample at time t. Returns True once the value is stable."""
        self._samples.append((t, value))
        # keep one sample older than the window so we know it is fully covered
        while len(self._samples) > 1 and self._samples[1][0] <= t - self.window_s:
            self._samples.popleft()
        return self.stable

    @property
    def covered_s(self) -> float:
        if len(self._samples) < 2:
            return 0.0
        return self._samples[-1][0] - self._samples[0][0]

    @property
    def stable(self) -> bool:
        if self.covered_s < self.window_s:
            return False
        values = [v for _, v in self._samples]
        if any(abs(v - self.target) > self.tolerance for v in values):
            return False
        return (max(values) - min(values)) <= self.max_spread

    @property
    def last(self) -> Optional[float]:
        return self._samples[-1][1] if self._samples else None
