"""Load bundled benchmark datasets (shipped inside the package)."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

_DATA = Path(__file__).parent / "data"


@cache
def load(name: str) -> dict[str, Any]:
    path = _DATA / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"Benchmark dataset not found: {name}")
    return json.loads(path.read_text(encoding="utf-8"))


def available() -> list[str]:
    return sorted(p.stem for p in _DATA.glob("*.json"))


def case_count() -> int:
    total = 0
    for name in available():
        data = load(name)
        total += len(data.get("cases", data.get("queries", [])))
    return total
