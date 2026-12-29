"""Tests for the persistent counting-table cache."""

from __future__ import annotations

import os
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import bijectioneer.formats.cpp as cpp_module
from bijectioneer import _tables
from bijectioneer._grammar import Grammar
from bijectioneer.formats import precompute
from bijectioneer.formats.cpp import Cpp


NESTED = '''
expr : "x" | "(" expr "+" expr ")"
'''


class TestTableSerialization(unittest.TestCase):
    def test_round_trip_preserves_empty_tables_and_large_counts(self) -> None:
        fingerprint = sha256(b"example grammar").digest()
        tables = [[0, 1, 2**128], [], [3, 4, 5]]
        payload = _tables.serialize_tables(fingerprint, tables, 3)
        self.assertEqual(_tables.parse_tables(payload, fingerprint, 3), (3, tables))

    def test_truncated_and_corrupted_payloads_are_rejected(self) -> None:
        fingerprint = sha256(b"example grammar").digest()
        payload = _tables.serialize_tables(fingerprint, [[0, 1, 2**128]], 3)
        for position in range(len(payload)):
            with self.subTest(position=position):
                self.assertIsNone(_tables.parse_tables(payload[:position], fingerprint, 1))
                corrupted = bytearray(payload)
                corrupted[position] ^= 1
                self.assertIsNone(_tables.parse_tables(bytes(corrupted), fingerprint, 1))

    def test_malformed_tables_are_rejected_even_with_a_valid_checksum(self) -> None:
        fingerprint = sha256(b"example grammar").digest()
        body = _tables.serialize_tables(fingerprint, [[1]], 1)[:-32]
        invalid = (
            body[:36] + (2**32 - 1).to_bytes(4, "little") + body[40:],
            body[:44] + b"\x02" + body[45:],
            body[:45] + (0).to_bytes(4, "little") + body[49:],
            body[:45] + (2**32 - 1).to_bytes(4, "little") + body[49:],
            body[:-1],
            body + b"\x00",
        )
        for malformed in invalid:
            with self.subTest(payload=malformed):
                payload = malformed + sha256(malformed).digest()
                self.assertIsNone(_tables.parse_tables(payload, fingerprint, 1))


class CacheEnvironment(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        cache = patch.dict(os.environ, BIJECTIONEER_CACHE_DIR=self._directory.name)
        cache.start()
        self.addCleanup(cache.stop)
        os.environ.pop("BIJECTIONEER_NO_CACHE", None)

    def cache_files(self) -> list[Path]:
        return sorted(Path(self._directory.name).glob("*.tables"))


class TestGrammarTableCache(CacheEnvironment):
    def test_precompute_reports_failed_write_but_ranking_still_works(self) -> None:
        blocked = Path(self._directory.name) / "file"
        blocked.touch()
        os.environ["BIJECTIONEER_CACHE_DIR"] = str(blocked)
        grammar = Grammar.from_text(NESTED)
        grammar._attach_cache("nested", 80)
        with patch.object(cpp_module, "_grammar", return_value=grammar):
            with self.assertRaisesRegex(SystemExit, "Could not write"):
                precompute.main()
        self.assertEqual(grammar.unrank(0), "x")
        self.assertEqual(grammar._persisted, -1)

    def test_final_cache_update_can_be_smaller_than_the_write_interval(self) -> None:
        grammar = Grammar.from_text(NESTED)
        grammar._attach_cache("nested", 80)
        grammar._fill_to(70)
        grammar._fill_to(80)
        self.assertEqual(grammar._persisted, 80)

    def test_corruption_beyond_the_validation_prefix_is_recomputed(self) -> None:
        definition = 'word : "a" | "b" | "a" word | "b" word'
        first = Grammar.from_text(definition)
        first._attach_cache("binary", 100)
        first._fill_to(100)
        path = self.cache_files()[0]
        original = path.read_bytes()
        payload = bytearray(original)
        position = 45  # Header and the first table's presence flag.
        for weight in range(65):
            size = int.from_bytes(payload[position : position + 4], "little")
            position += 4
            if weight == 64:
                payload[position] ^= 1
            position += size
        path.write_bytes(payload)

        loaded = Grammar.from_text(definition)
        loaded._attach_cache("binary", 100)
        loaded._fill_to(100)
        self.assertEqual(loaded.count_strings(64), 2**64)
        self.assertEqual(loaded.unrank(2**64), first.unrank(2**64))
        self.assertEqual(path.read_bytes(), original)

    def test_tables_persist_and_reload_bit_identically(self) -> None:
        first = Grammar.from_text(NESTED)
        first._attach_cache("nested", 200)
        expected = [first.unrank(index) for index in range(50)]
        first._fill_to(150)
        self.assertEqual(len(self.cache_files()), 1)

        second = Grammar.from_text(NESTED)
        second._attach_cache("nested", 200)
        second._fill_to(150)
        self.assertGreaterEqual(second._filled, 150)
        for weight in range(151):
            self.assertEqual(
                second.count_strings(weight), first.count_strings(weight)
            )
        self.assertEqual([second.unrank(i) for i in range(50)], expected)
        self.assertEqual([second.rank(value) for value in expected], list(range(50)))

    def test_persist_cap_bounds_the_file_and_extension_still_works(self) -> None:
        first = Grammar.from_text(NESTED)
        first._attach_cache("capped", 80)
        first._fill_to(150)

        second = Grammar.from_text(NESTED)
        second._attach_cache("capped", 80)
        second._fill_to(120)
        for weight in range(121):
            self.assertEqual(
                second.count_strings(weight), first.count_strings(weight)
            )

    def test_corrupt_and_mismatched_files_fall_back_to_computing(self) -> None:
        first = Grammar.from_text(NESTED)
        first._attach_cache("broken", 200)
        first._fill_to(100)
        path = self.cache_files()[0]

        for payload in (b"garbage", path.read_bytes()[:40]):
            path.write_bytes(payload)
            grammar = Grammar.from_text(NESTED)
            grammar._attach_cache("broken", 200)
            grammar._fill_to(100)
            self.assertEqual(grammar.unrank(0), "x")

        # The fingerprint keeps grammars with the same name in separate files.
        other = Grammar.from_text('word : "a" | "b" | "a" word | "b" word')
        other._attach_cache("broken", 200)
        other._fill_to(100)
        self.assertEqual(other.unrank(2), "aa")
        self.assertEqual(len(self.cache_files()), 2)

    def test_no_cache_environment_disables_persistence(self) -> None:
        os.environ["BIJECTIONEER_NO_CACHE"] = "1"
        grammar = Grammar.from_text(NESTED)
        grammar._attach_cache("disabled", 200)
        grammar._fill_to(150)
        self.assertEqual(self.cache_files(), [])

    def test_small_uses_never_touch_the_cache_file(self) -> None:
        grammar = Grammar.from_text(NESTED)
        grammar._attach_cache("tiny", 200)
        self.assertEqual(grammar.unrank(0), "x")
        self.assertEqual(self.cache_files(), [])

    def test_cache_fingerprint_uses_table_layout_version_2(self) -> None:
        grammar = Grammar.from_text(NESTED)
        v1 = sha256(
            repr(("bijectioneer-tables-1", grammar.start, dict(grammar.rules))).encode()
        ).digest()
        v2 = sha256(
            repr(("bijectioneer-tables-2", grammar.start, dict(grammar.rules))).encode()
        ).digest()
        self.assertEqual(grammar._fingerprint, v2)
        self.assertNotEqual(grammar._fingerprint, v1)

        # A stale v1 cache file at the target path is rejected and recomputed.
        grammar._attach_cache("nested", 100)
        assert grammar._cache_path is not None
        stale = _tables.serialize_tables(v1, [[0] * 101], 101)
        grammar._cache_path.parent.mkdir(parents=True, exist_ok=True)
        grammar._cache_path.write_bytes(stale)
        grammar._fill_to(100)
        self.assertGreater(grammar.count_strings(1), 0)
        self.assertNotEqual(grammar._cache_path.read_bytes(), stale)


class TestFormatTableCache(CacheEnvironment):
    def setUp(self) -> None:
        super().setUp()
        self._saved_grammar = cpp_module._shared_grammar
        cpp_module._shared_grammar = None

    def tearDown(self) -> None:
        cpp_module._shared_grammar = self._saved_grammar
        super().tearDown()

    def test_cpp_first_use_persists_and_a_fresh_process_state_loads(self) -> None:
        # Check weight lookup on both sides of the cache limit.
        probes = (7, 1 << 300, 1 << 700, 1 << 1500)
        warm = Cpp()
        warm._grammar._fill_to(warm._grammar._persist_cap)
        expected = [warm.unrank(index) for index in probes]
        self.assertEqual(len(self.cache_files()), 1)

        cpp_module._shared_grammar = None
        again = Cpp()
        for index, value in zip(probes, expected):
            self.assertEqual(again.unrank(index), value)
            self.assertEqual(again.rank(value), index)


if __name__ == "__main__":
    unittest.main(verbosity=2)
