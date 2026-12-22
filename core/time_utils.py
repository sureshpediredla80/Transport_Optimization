"""Time conversion utilities (minutes since midnight <-> HH:MM)."""

from __future__ import annotations

import math


def format_minutes(minutes: float | None) -> str:
    """Format minutes since midnight as HH:MM (wraps cleanly past 24h)."""
    if minutes is None or not math.isfinite(minutes):
        return "--:--"
    total = int(round(minutes))
    hh = (total // 60) % 24
    mm = total % 60
    return f"{hh:02d}:{mm:02d}"


def floor_window(minutes: float, window_width_min: int = 30) -> int:
    """Bucket a timestamp into the start of its demand window."""
    if window_width_min <= 0:
        raise ValueError("window_width_min must be > 0")
    return int(math.floor(minutes / window_width_min) * window_width_min)
