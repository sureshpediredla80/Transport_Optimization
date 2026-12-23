"""JSON-safe conversion helpers (adapted from TransitIQ orchestrator.make_json_safe)."""

from __future__ import annotations

import math
from datetime import date, datetime
from pathlib import Path
from typing import Any

import numpy as np

try:
    import pandas as pd
except ImportError:
    pd = None


def make_json_safe(obj: Any) -> Any:
    """Recursively convert NumPy/Pandas/datetime/NaN values into plain JSON types."""
    if isinstance(obj, dict):
        return {
            str(k): make_json_safe(v)
            for k, v in obj.items()
            if not (isinstance(k, str) and k.startswith("_"))
        }
    if pd is not None and isinstance(obj, pd.DataFrame):
        return make_json_safe(obj.to_dict("records"))
    if pd is not None and isinstance(obj, pd.Series):
        return make_json_safe(obj.to_dict())
    if isinstance(obj, (list, tuple)):
        return [make_json_safe(v) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return [make_json_safe(v) for v in sorted(obj, key=str)]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if math.isfinite(val) else None
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    if pd is not None and (obj is pd.NA or obj is pd.NaT):
        return None
    if isinstance(obj, Path):
        return str(obj)
    return str(obj)
