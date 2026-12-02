"""Storage abstraction. Local filesystem for dev; the interface is the seam an
S3-compatible backend plugs into for production. Keys are server-generated and
path-traversal-safe."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> str: ...
    def read(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...


_SAFE_KEY = re.compile(r"[^a-zA-Z0-9_\-./]")


def _sanitize(key: str) -> str:
    key = _SAFE_KEY.sub("_", key)
    # defense in depth against traversal
    return key.replace("..", "_").lstrip("/")


class LocalStorage:
    def __init__(self, base_dir: str) -> None:
        self.base = Path(base_dir).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.base / _sanitize(key)).resolve()
        if not str(path).startswith(str(self.base)):
            raise ValueError("Resolved path escapes storage root.")
        return path

    def save(self, key: str, data: bytes) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()
