"""Sample faster when a value is close to a limit, slower when it is far away."""
from __future__ import annotations

from typing import Optional, Sequence, Tuple

DEFAULT_BANDS: Tuple[Tuple[float, float], ...] = ((5.0, 0.1), (10.0, 0.2), (20.0, 0.5))


def adaptive_interval(value: float, low: Optional[float] = None, high: Optional[float] = None,
                      bands: Sequence[Tuple[float, float]] = DEFAULT_BANDS,
                      default_s: float = 1.0) -> float:
    distances = [abs(value - lim) for lim in (low, high) if lim is not None]
    if not distances:
        return default_s
    d = min(distances)
    for max_distance, interval in sorted(bands):
        if d <= max_distance:
            return interval
    return default_s
