"""Cache exact grammar counts through a capped weight across processes.

Each file holds one grammar's tables. Loading checks the payload checksum,
grammar fingerprint, and a freshly computed prefix of each table. The next
write replaces corrupt or incompatible files. Use a trusted directory.
The checksum detects accidental corruption only.

Set ``BIJECTIONEER_CACHE_DIR`` to override the platform cache directory or
``BIJECTIONEER_NO_CACHE`` to disable persistence.
"""

from __future__ import annotations

from contextlib import suppress
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile


_MAGIC = b"BJT2"


def default_cache_path(name: str, fingerprint: str) -> Path | None:
    """Return the cache file path for ``name``, or ``None`` when disabled."""

    if os.environ.get("BIJECTIONEER_NO_CACHE"):
        return None
    override = os.environ.get("BIJECTIONEER_CACHE_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches" / "bijectioneer"
    elif sys.platform.startswith("win"):
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            return None
        base = Path(local) / "bijectioneer" / "cache"
    else:
        xdg = os.environ.get("XDG_CACHE_HOME")
        base = (Path(xdg) if xdg else Path.home() / ".cache") / "bijectioneer"
    return base / f"{name}-{fingerprint[:16]}.tables"


def serialize_tables(
    fingerprint: bytes,
    tables: list[list[int]],
    levels: int,
) -> bytes:
    """Encode ``levels`` entries of each table into one cache payload."""

    parts = [
        _MAGIC,
        fingerprint,
        levels.to_bytes(4, "little"),
        len(tables).to_bytes(4, "little"),
    ]
    for table in tables:
        if not table:
            parts.append(b"\x00")
            continue
        parts.append(b"\x01")
        for value in table[:levels]:
            encoded = value.to_bytes((value.bit_length() + 7) // 8 or 1, "little")
            parts.append(len(encoded).to_bytes(4, "little"))
            parts.append(encoded)
    payload = b"".join(parts)
    return payload + sha256(payload).digest()


def parse_tables(
    payload: bytes, fingerprint: bytes, expected_tables: int
) -> tuple[int, list[list[int]]] | None:
    """Decode a cache payload, or return ``None`` when it does not fit."""

    try:
        if (
            len(payload) < 76
            or payload[:4] != _MAGIC
            or payload[4:36] != fingerprint
            or sha256(memoryview(payload)[:-32]).digest() != payload[-32:]
        ):
            return None
        from_bytes = int.from_bytes
        levels = from_bytes(payload[36:40], "little")
        table_count = from_bytes(payload[40:44], "little")
        end = len(payload) - 32
        if table_count != expected_tables or levels < 1 or table_count > end - 44:
            return None
        view = memoryview(payload)
        position = 44
        tables: list[list[int]] = []
        for _ in range(table_count):
            if position >= end:
                return None
            present = payload[position]
            position += 1
            if not present:
                tables.append([])
                continue
            if present != 1 or levels > (end - position) // 5:
                return None
            entries: list[int] = []
            for _level in range(levels):
                if position + 4 > end:
                    return None
                size = from_bytes(view[position : position + 4], "little")
                position += 4
                if size < 1 or position + size > end:
                    return None
                entries.append(from_bytes(view[position : position + size], "little"))
                position += size
            tables.append(entries)
        if position != end:
            return None
        return levels, tables
    except (IndexError, ValueError):
        return None


def read_file(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def write_file(path: Path, payload: bytes) -> bool:
    """Atomically write ``payload`` and report whether it reached disk."""

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handle, staged = tempfile.mkstemp(
            dir=path.parent, prefix=path.name, suffix=".tmp"
        )
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(payload)
            os.replace(staged, path)
            return True
        except BaseException:
            with suppress(OSError):
                os.unlink(staged)
            raise
    except OSError:
        return False
