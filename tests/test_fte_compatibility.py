"""Dependency-free invariants for libfte ranked-format compatibility."""

from __future__ import annotations

import unittest

from bijectioneer import Bijection
from bijectioneer.formats import (
    FinitePrefix,
    FinitePrefixError,
    format_names,
    format_versions,
    get_format,
)


# Each fingerprint binds the published format identity to the prefix size.
_PREFIX_SIZE = 1_000_000
_FINGERPRINTS = {
    ("cpp", 1): "8fb349dbd42aec2a339adba7cf7866a58f1d1ef0320dc1eda026877c528eea79",
    ("card_number_syntax", 1): "7927c7888f90993496ea0e60814dac56f72f6308e16046ee4f6c764bf0273c9b",
    ("email_address", 1): "f0fbde9b4d83d6839befa7393d714ff31496f74994cc10dafb62fd2eaa86448a",
}


class TestFTERankedFormatInvariants(unittest.TestCase):
    def test_every_published_version_has_a_fingerprint(self) -> None:
        versions = {
            (name, version)
            for name in format_names()
            for version in format_versions(name)
        }
        self.assertEqual(versions, set(_FINGERPRINTS))
        self.assertEqual(len(set(_FINGERPRINTS.values())), len(versions))

    def test_pinned_formats_match_the_wire_contract(self) -> None:
        for (name, version), expected in _FINGERPRINTS.items():
            with self.subTest(format=name, version=version):
                pinned = get_format(name, version=version)
                fmt = FinitePrefix(pinned, cardinality=_PREFIX_SIZE)
                self.assertIsInstance(fmt, Bijection)
                self.assertIs(type(fmt.cardinality), int)
                self.assertEqual(fmt.cardinality, _PREFIX_SIZE)
                self.assertEqual(fmt.identity, pinned.identity)
                self.assertIs(type(fmt.fingerprint), bytes)
                self.assertEqual(fmt.fingerprint, bytes.fromhex(expected))

                for index in (0, _PREFIX_SIZE // 2, _PREFIX_SIZE - 1):
                    value = fmt.unrank(index)
                    rank = fmt.rank(value)
                    self.assertIs(type(rank), int)
                    self.assertEqual(rank, index)
                    self.assertEqual(fmt.unrank(rank), value)

                excluded = pinned.unrank(_PREFIX_SIZE)
                with self.assertRaises(FinitePrefixError):
                    fmt.rank(excluded)
                with self.assertRaises(FinitePrefixError):
                    fmt.unrank(_PREFIX_SIZE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
