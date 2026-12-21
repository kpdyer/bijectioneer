"""Check that every published ordering stays registered and matches its frozen ranks."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from generate_format_version_vectors import (  # noqa: E402
    build_entry,
    check_released,
    load_vectors,
)

from bijectioneer.formats._versioning import (  # noqa: E402
    _vector_targets,
    format_identity,
)


class TestFormatVersionVectors(unittest.TestCase):
    def test_previous_release_may_be_extended_but_not_rewritten(self) -> None:
        key, entry = next(iter(load_vectors().items()))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "released.json"
            path.write_text(json.dumps({key: entry}), encoding="utf-8")
            check_released(path)
            for old in ({"removed": entry}, {key: {**entry, "prefix_count": 0}}):
                path.write_text(json.dumps(old), encoding="utf-8")
                with self.assertRaisesRegex(SystemExit, "Removed or changed"):
                    check_released(path)

    def test_every_published_version_has_frozen_vectors(self) -> None:
        vectors = load_vectors()
        expected = {
            format_identity(name, version, parameters).decode("utf-8")
            for name, version, parameters, _ in _vector_targets()
        }

        missing = sorted(expected - vectors.keys())
        self.assertFalse(
            missing,
            "published format versions without frozen vectors: "
            f"{missing}; run PYTHONPATH=src python3 "
            "tests/generate_format_version_vectors.py",
        )

        orphaned = sorted(vectors.keys() - expected)
        self.assertFalse(
            orphaned,
            f"Missing catalog entries for {orphaned}. Keep all published versions.",
        )

    def test_every_published_ordering_matches_its_frozen_vectors(self) -> None:
        vectors = load_vectors()
        self.assertTrue(vectors, "no frozen vectors found")
        for name, version, parameters, prefix_count in _vector_targets():
            key = format_identity(name, version, parameters).decode("utf-8")
            with self.subTest(ordering=key):
                frozen = vectors[key]
                live = build_entry(name, version, parameters, prefix_count)
                self.assertEqual(
                    live,
                    frozen,
                    f"{key} no longer matches its frozen vectors. "
                    "Restore its ordering or publish a new version.",
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
