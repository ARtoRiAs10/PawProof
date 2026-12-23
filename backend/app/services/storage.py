"""Private local file storage.

Files are stored under MEDIA_ROOT with random keys and are never served
statically. Access always goes through authenticated API endpoints.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from app.core.config import get_settings


def _root() -> Path:
    root = get_settings().media_root
    root.mkdir(parents=True, exist_ok=True)
    return root


def _resolve(key: str) -> Path:
    # Reject traversal and absolute paths.
    pure = PurePosixPath(key)
    if pure.is_absolute() or ".." in pure.parts or not key:
        raise ValueError("Invalid storage key")
    root = _root().resolve()
    target = (root / key).resolve()
    if root not in target.parents and target != root:
        raise ValueError("Invalid storage key")
    return target


def save_bytes(key: str, data: bytes) -> None:
    target = _resolve(key)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)


def read_bytes(key: str) -> bytes:
    return _resolve(key).read_bytes()


def exists(key: str) -> bool:
    try:
        return _resolve(key).is_file()
    except ValueError:
        return False


def delete(key: str) -> None:
    try:
        target = _resolve(key)
        if target.is_file():
            target.unlink()
    except (ValueError, OSError):
        pass
