"""Behavior of the versioned catalog registry and its wire identities."""

from __future__ import annotations

import unittest
from enum import Enum

from bijectioneer import Bijection
from bijectioneer.formats import (
    Cpp,
    FinitePrefix,
    FormatError,
    VersionedFormat,
    card_number_syntax,
    email_address,
    format_names,
    format_versions,
    get_format,
    latest_version,
)
from bijectioneer.formats._versioning import VersionSpec, format_identity
from bijectioneer.formats.card_number_syntax import CARDINALITY


class TestRegistry(unittest.TestCase):
    def test_registry_lists_every_catalog_format(self) -> None:
        self.assertEqual(
            format_names(), ("card_number_syntax", "cpp", "email_address")
        )

    def test_every_format_publishes_version_one(self) -> None:
        for name in format_names():
            with self.subTest(format=name):
                self.assertEqual(format_versions(name), (1,))
                self.assertEqual(latest_version(name), 1)

    def test_unknown_format_name_is_rejected(self) -> None:
        for function in (format_versions, latest_version):
            with self.subTest(function=function.__name__):
                with self.assertRaises(ValueError):
                    function("no_such_format")
        with self.assertRaises(ValueError):
            get_format("no_such_format", version=1)

    def test_unpublished_version_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            get_format("cpp", version=99)

    def test_version_defaults_to_the_latest_published_version(self) -> None:
        for name in format_names():
            with self.subTest(format=name):
                floating = get_format(name)
                self.assertEqual(floating.version, latest_version(name))
                self.assertEqual(floating, get_format(name, version=1))

    def test_version_must_be_an_integer(self) -> None:
        for version in (True, "1", 1.0):
            with self.subTest(version=version):
                with self.assertRaises(TypeError):
                    get_format("cpp", version=version)  # type: ignore[arg-type]

    def test_parameters_are_validated_by_the_format(self) -> None:
        # Every current factory rejects extra parameters.
        for name in format_names():
            with self.subTest(format=name):
                with self.assertRaises(TypeError):
                    get_format(name, version=1, width=9)


class TestVersionedFormat(unittest.TestCase):
    def test_only_get_format_creates_catalog_pins(self) -> None:
        self.assertIsInstance(get_format("cpp", version=1), VersionedFormat)
        with self.assertRaisesRegex(TypeError, "get_format"):
            VersionedFormat()
        with self.assertRaises(TypeError):
            VersionedFormat("cpp", 1, {}, email_address)  # type: ignore[call-arg]

    def test_pinned_metadata_is_read_only(self) -> None:
        pinned = get_format("email_address", version=1)
        for field in ("name", "version", "parameters", "identity", "cardinality"):
            with self.subTest(field=field), self.assertRaises(AttributeError):
                setattr(pinned, field, None)

    def test_identity_uses_the_catalog_name_for_string_enums(self) -> None:
        class Name(str, Enum):
            EMAIL = "email_address"

        pinned = get_format(Name.EMAIL, version=1)
        self.assertEqual(pinned, get_format("email_address", version=1))
        self.assertEqual(repr(pinned), "get_format('email_address', version=1)")

    def test_versioned_format_matches_the_direct_constructor(self) -> None:
        pinned = get_format("cpp", version=1)
        direct = Cpp()
        for index in (0, 1, 42, 1_000):
            with self.subTest(index=index):
                value = pinned.unrank(index)
                self.assertEqual(value, direct.unrank(index))
                self.assertEqual(pinned.rank(value), index)

    def test_versioned_presets_match_the_direct_presets(self) -> None:
        for name, preset in (
            ("email_address", email_address),
            ("card_number_syntax", card_number_syntax),
        ):
            with self.subTest(format=name):
                pinned = get_format(name, version=1)
                value = preset.unrank(1_000)
                self.assertEqual(pinned.unrank(1_000), value)
                self.assertEqual(pinned.rank(value), 1_000)

    def test_identity_is_stable_and_release_independent(self) -> None:
        self.assertEqual(
            get_format("cpp", version=1).identity, b"bijectioneer:format:cpp:v1"
        )
        self.assertEqual(
            get_format("email_address", version=1).identity,
            b"bijectioneer:format:email_address:v1",
        )
        self.assertEqual(
            get_format("card_number_syntax", version=1).identity,
            b"bijectioneer:format:card_number_syntax:v1",
        )

    def test_identity_distinguishes_name_version_and_parameters(self) -> None:
        identities = {
            format_identity("cpp", 1, {}),
            format_identity("cpp", 2, {}),
            format_identity("email_address", 1, {}),
            format_identity("example", 1, {"alphabet": "01", "width": 512}),
            format_identity("example", 1, {"alphabet": "01", "width": 513}),
            format_identity("example", 2, {"alphabet": "01", "width": 512}),
        }
        self.assertEqual(len(identities), 6)

    def test_identity_is_canonical_across_parameter_order(self) -> None:
        self.assertEqual(
            format_identity("example", 1, {"alphabet": "01", "width": 512}),
            format_identity("example", 1, {"width": 512, "alphabet": "01"}),
        )
        self.assertEqual(
            format_identity("example", 1, {"alphabet": "01", "width": 512}),
            b'bijectioneer:format:example:v1:{"alphabet":"01","width":512}',
        )

    def test_equality_and_hash_follow_identity(self) -> None:
        first = get_format("email_address", version=1)
        second = get_format("email_address")
        other = get_format("card_number_syntax", version=1)
        self.assertEqual(first, second)
        self.assertEqual(hash(first), hash(second))
        self.assertNotEqual(first, other)
        self.assertNotEqual(first, object())

    def test_exposed_metadata_and_repr(self) -> None:
        fmt = get_format("card_number_syntax", version=1)
        self.assertEqual(fmt.name, "card_number_syntax")
        self.assertEqual(fmt.version, 1)
        self.assertEqual(fmt.parameters, {})
        self.assertEqual(repr(fmt), "get_format('card_number_syntax', version=1)")
        fmt.parameters["corrupted"] = True
        self.assertEqual(fmt.parameters, {})

    def test_versioned_format_is_a_bijection(self) -> None:
        fmt = get_format("email_address", version=1)
        self.assertIsInstance(fmt, Bijection)
        value = "release@example.com"
        self.assertEqual(fmt.unrank(fmt.rank(value)), value)

    def test_wrapped_errors_propagate(self) -> None:
        fmt = get_format("email_address", version=1)
        with self.assertRaises(FormatError):
            fmt.rank("Not An Address")


class TestFinitePrefixIntegration(unittest.TestCase):
    def test_prefix_respects_direct_and_pinned_format_sizes(self) -> None:
        for cards in (card_number_syntax, get_format("card_number_syntax", version=1)):
            with self.subTest(cards=cards):
                self.assertEqual(cards.cardinality, CARDINALITY)
                full = FinitePrefix(cards, cardinality=CARDINALITY, identity=b"cards")
                self.assertEqual(full.unrank(CARDINALITY - 1), "6599999999999999")
                with self.assertRaisesRegex(ValueError, "cardinality exceeds"):
                    FinitePrefix(cards, cardinality=CARDINALITY + 1, identity=b"cards")

    def test_undeclared_cardinality_is_none(self) -> None:
        self.assertIsNone(email_address.cardinality)
        for name in ("email_address", "cpp"):
            self.assertIsNone(get_format(name, version=1).cardinality)

    def test_identity_defaults_to_the_versioned_format(self) -> None:
        fmt = get_format("email_address", version=1)
        finite = FinitePrefix(fmt, cardinality=10**6)
        self.assertEqual(finite.identity, fmt.identity)
        self.assertEqual(finite.unrank(42), "a@a.bq")

    def test_explicit_identity_still_wins(self) -> None:
        fmt = get_format("email_address", version=1)
        finite = FinitePrefix(fmt, cardinality=1_000, identity=b"custom")
        self.assertEqual(finite.identity, b"custom")

    def test_identity_is_still_required_for_plain_bijections(self) -> None:
        with self.assertRaises(TypeError):
            FinitePrefix(email_address, cardinality=1_000)


class TestVersionSpecValidation(unittest.TestCase):
    def test_rejects_invalid_declarations(self) -> None:
        with self.assertRaises(TypeError):
            VersionSpec("not callable")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            VersionSpec(Cpp, vector_parameters=())
        with self.assertRaises(TypeError):
            VersionSpec(Cpp, vector_parameters=({1: "x"},))  # type: ignore[dict-item]
        with self.assertRaises(ValueError):
            VersionSpec(Cpp, vector_prefix_count=0)

    def test_rejects_unserializable_parameters(self) -> None:
        with self.assertRaises(TypeError):
            format_identity("cpp", 1, {"callback": object()})


if __name__ == "__main__":
    unittest.main(verbosity=2)
