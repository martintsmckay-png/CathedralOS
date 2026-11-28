"""PZ-004.4: atomic save-slot replacement with explicit directory-durability reporting."""

from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path
from typing import Any


PROTOCOL_VERSION = "PZ-004.4"


class AtomicSaveError(Exception):
    """Raised when staging, writing, syncing, or replacing a save slot fails."""


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("Save write made no progress.")
        view = view[written:]


def _fsync_directory(directory: Path) -> None:
    o_dir = getattr(os, "O_DIRECTORY", 0)
    dir_fd = os.open(directory, os.O_RDONLY | o_dir)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)


def write_save_slot(target_path: Path, payload: bytes) -> dict[str, Any]:
    """
    Replace target_path with payload bytes without creating missing parent directories.
    Leaves any existing target_path untouched if staging, writing, or os.replace fails.
    """
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise TypeError("Save payload must be bytes-like.")

    raw_bytes = bytes(payload)
    target = Path(target_path)
    parent = target.parent

    if not parent.is_dir():
        raise AtomicSaveError(f"Destination parent directory does not exist: {parent}")

    temp_path = parent / f".tmp.{target.name}.{os.getpid()}.{secrets.token_hex(6)}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY

    fd = -1
    replaced = False
    try:
        fd = os.open(temp_path, flags, 0o600)
        _write_all(fd, raw_bytes)
        os.fsync(fd)
        os.close(fd)
        fd = -1

        os.replace(temp_path, target)
        replaced = True
    except Exception as exc:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if not replaced and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass
        raise AtomicSaveError(f"Failed to replace save slot {target}: {exc}") from exc

    durability_confirmed = True
    durability_error: str | None = None
    try:
        _fsync_directory(parent)
    except OSError as exc:
        durability_confirmed = False
        durability_error = str(exc)

    return {
        "protocol_version": PROTOCOL_VERSION,
        "target_path": str(target),
        "bytes_written": len(raw_bytes),
        "sha256": _sha256_bytes(raw_bytes),
        "replaced": replaced,
        "durability_confirmed": durability_confirmed,
        "durability_error": durability_error,
        "crash_durability_guarantee": "best_effort_platform_fsync",
    }
