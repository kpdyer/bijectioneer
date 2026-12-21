"""Unit tests for finite rank prefixes."""

from __future__ import annotations

import unittest
from typing import Any

from bijectioneer import Bijection, RankError
from bijectioneer.formats import FinitePrefix, FinitePrefixError, get_format


class DecimalCode:
    """Zero-padded decimal strings of one fixed width, in numeric order."""

    def __init__(self, width: int) -> None:
        self.width = width

    def rank(self, value: str) -> int:
        if len(value) != self.width or not value.isdigit():
            raise RankError("not a decimal code")
        return int(value)

    def unrank(self, index: int) -> str:
        if index >= 10**self.width:
            raise RankError("index is outside the decimal code space")
        return str(index).zfill(self.width)

    def __repr__(self) -> str:
        return f"DecimalCode({self.width})"


class TestFinitePrefix(unittest.TestCase):
    def test_restricts_a_bijection_to_an_exact_contiguous_prefix(self) -> None:
        codes = DecimalCode(3)
        prefix = FinitePrefix(
            codes,
            cardinality=100,
            identity=b"test:decimal-code-3:first-100",
        )

        self.assertIsInstance(prefix, Bijection)
        self.assertEqual(prefix.unrank(0), "000")
        self.assertEqual(prefix.unrank(99), "099")
        self.assertEqual(prefix.rank("042"), 42)
        self.assertIs(prefix.bijection, codes)
        with self.assertRaises(FinitePrefixError):
            prefix.unrank(100)
        with self.assertRaises(FinitePrefixError):
            prefix.rank("100")

    def test_fingerprint_names_both_ordering_and_cardinality(self) -> None:
        def build(cardinality: int, identity: bytes) -> FinitePrefix[str]:
            return FinitePrefix(
                DecimalCode(6),
                cardinality=cardinality,
                identity=identity,
            )

        first = build(1_000_000, b"test:digits-v1")
        same = build(1_000_000, b"test:digits-v1")
        other_size = build(999_999, b"test:digits-v1")
        other_ordering = build(1_000_000, b"test:digits-v2")

        self.assertIsInstance(first.fingerprint, bytes)
        self.assertEqual(first.fingerprint, same.fingerprint)
        self.assertNotEqual(first.fingerprint, other_size.fingerprint)
        self.assertNotEqual(first.fingerprint, other_ordering.fingerprint)

    def test_nested_prefixes_can_only_shrink_or_keep_their_size(self) -> None:
        codes = FinitePrefix(DecimalCode(3), cardinality=100, identity=b"codes")
        same = FinitePrefix(codes, cardinality=100)
        self.assertEqual(same.fingerprint, codes.fingerprint)
        self.assertEqual(FinitePrefix(codes, cardinality=50).unrank(49), "049")
        with self.assertRaisesRegex(ValueError, "cardinality exceeds"):
            FinitePrefix(codes, cardinality=101)

    def test_only_the_matching_pin_can_supply_a_catalog_identity(self) -> None:
        pinned = get_format("email_address", version=1)
        prefix = FinitePrefix(pinned, cardinality=100, identity=pinned.identity)
        self.assertEqual(
            FinitePrefix(prefix, cardinality=10).fingerprint,
            FinitePrefix(pinned, cardinality=10).fingerprint,
        )
        for other in (DecimalCode(3), get_format("cpp", version=1)):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "reserved"):
                FinitePrefix(other, cardinality=100, identity=pinned.identity)

        class ClaimedIdentity(DecimalCode):
            identity = pinned.identity

        with self.assertRaisesRegex(ValueError, "reserved"):
            FinitePrefix(ClaimedIdentity(3), cardinality=100)

    def test_unknown_capacity_does_not_probe_the_wrapped_bijection(self) -> None:
        class LazyCode(DecimalCode):
            def unrank(self, index: int) -> str:
                raise AssertionError("construction must not unrank a value")

        FinitePrefix(LazyCode(10_000), cardinality=10**10_000, identity=b"lazy")

    def test_validates_constructor_and_wrapped_ranks(self) -> None:
        valid = DecimalCode(6)

        class FormatClass:
            def rank(self, value: str) -> int:
                return 0

            def unrank(self, index: int) -> str:
                return "0"

        for candidate in (object(), FormatClass):
            with self.subTest(candidate=candidate), self.assertRaises(TypeError):
                FinitePrefix(candidate, cardinality=1, identity=b"test")  # type: ignore[arg-type]

        for cardinality, error in (
            (True, TypeError),
            (1.0, TypeError),
            (0, ValueError),
            (-1, ValueError),
        ):
            with self.subTest(cardinality=cardinality), self.assertRaises(error):
                FinitePrefix(
                    valid,
                    cardinality=cardinality,  # type: ignore[arg-type]
                    identity=b"test",
                )

        for identity, error in (("test", TypeError), (b"", ValueError)):
            with self.subTest(identity=identity), self.assertRaises(error):
                FinitePrefix(
                    valid,
                    cardinality=1,
                    identity=identity,  # type: ignore[arg-type]
                )

        class BadRank:
            def rank(self, value: str) -> Any:
                return True

            def unrank(self, index: int) -> str:
                return "bad"

        broken = FinitePrefix(BadRank(), cardinality=1, identity=b"bad-rank")
        with self.assertRaises(FinitePrefixError):
            broken.rank("bad")

    def test_repr_exposes_the_wire_relevant_configuration(self) -> None:
        prefix = FinitePrefix(
            DecimalCode(6), cardinality=1_000_000, identity=b"digits-v1"
        )
        self.assertEqual(
            repr(prefix),
            "FinitePrefix(DecimalCode(6), cardinality=1000000, "
            "identity=b'digits-v1')",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
