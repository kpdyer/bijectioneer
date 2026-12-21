"""Freeze rank vectors for newly published catalog format versions.

From the repository root, add new orderings without changing existing ones.

    PYTHONPATH=src python3 tests/generate_format_version_vectors.py

Use ``--check-released PATH`` to check a previous release's JSON without writing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from bijectioneer import RankError
from bijectioneer.formats import get_format
from bijectioneer.formats._versioning import _vector_targets, format_identity


VECTORS_PATH = Path(__file__).parent / "data" / "format_version_vectors.json"

# Fibonacci ranks sample the start of each ordering. Powers of two probe
# longer values. Skip indices beyond a finite format's last rank.
SPOT_INDICES = (
    0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 2**16, 2**32, 2**63,
    2**256 - 1, 2**512 - 1,
)

# First rank of each new card length and the exclusive end of the v1 domain.
CARD_BOUNDARIES = (10**12, 3_600_000_000_000, 23_800_000_000_000, 2_224_800_000_000_000)


def build_entry(
    name: str,
    version: int,
    parameters: dict[str, object],
    prefix_count: int,
) -> dict[str, object]:
    """Compute the frozen vectors for one published ordering."""

    fmt = get_format(name, version=version, **parameters)

    spot_values: dict[str, str] = {}
    indices = list(SPOT_INDICES)
    if (name, version) == ("card_number_syntax", 1):
        for boundary in CARD_BOUNDARIES:
            indices.extend((boundary - 1, boundary))
    for index in indices:
        try:
            value = fmt.unrank(index)
        except RankError:
            continue
        if fmt.rank(value) != index:
            raise RuntimeError(
                f"{fmt!r} failed to round-trip spot index {index}"
            )
        spot_values[str(index)] = value

    digest = hashlib.sha256()
    actual_count = 0
    for index in range(prefix_count):
        try:
            value = fmt.unrank(index)
        except RankError:
            break
        if fmt.rank(value) != index:
            raise RuntimeError(
                f"{fmt!r} failed to round-trip prefix index {index}"
            )
        encoded = value.encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        actual_count += 1
    if actual_count == 0:
        raise RuntimeError(f"{fmt!r} produced an empty rank prefix")

    return {
        "format": name,
        "version": version,
        "parameters": parameters,
        "prefix_count": actual_count,
        "prefix_sha256": digest.hexdigest(),
        "spot_values": spot_values,
    }


def load_vectors() -> dict[str, dict[str, object]]:
    if not VECTORS_PATH.is_file():
        return {}
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def check_released(path: Path) -> None:
    """Require every released entry even if a registry entry was removed."""
    released = json.loads(path.read_text(encoding="utf-8"))
    current = load_vectors()
    changed = [key for key, entry in released.items() if current.get(key) != entry]
    if changed:
        raise SystemExit(f"Removed or changed released format vectors: {', '.join(changed)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-released", type=Path, metavar="PATH")
    args = parser.parse_args()
    if args.check_released is not None:
        check_released(args.check_released)
        return

    vectors = load_vectors()
    added = 0
    for name, version, parameters, prefix_count in _vector_targets():
        key = format_identity(name, version, parameters).decode("utf-8")
        if key in vectors:
            continue
        print(f"freezing {key}")
        vectors[key] = build_entry(name, version, parameters, prefix_count)
        added += 1

    if added:
        VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTORS_PATH.write_text(
            json.dumps(vectors, sort_keys=True, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
    print(f"{added} added, {len(vectors)} total in {VECTORS_PATH}")


if __name__ == "__main__":
    main()
