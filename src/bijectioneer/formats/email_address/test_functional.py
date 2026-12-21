import unittest

from bijectioneer.formats import FormatError, _support
from bijectioneer.formats.email_address.definition import SPEC


_ATEXT = (
    "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "!#$%&'*+-/=?^_`{|}~"
)
_LABEL_START = "abcdefghijklmnopqrstuvwxyz0123456789"
_LETTERS = "abcdefghijklmnopqrstuvwxyz"


class TestEmailAddress(_support.FormatFunctionalTests):
    spec = SPEC

    def test_readme_rank_examples(self) -> None:
        fmt = self.spec.factory()
        examples = {
            "a@a.aa": 0,
            "a@b.cc": 730,
            "x@y.zz": 576_627,
            "alice@example.com": 81_749_691_019_611_555_221_059_232,
            "bob@example.org": 23_228_885_659_385_480_836_040,
        }
        for value, expected_rank in examples.items():
            with self.subTest(value=value):
                self.assertEqual(fmt.rank(value), expected_rank)

    def test_readme_unrank_examples(self) -> None:
        fmt = self.spec.factory()
        examples = {
            0: "a@a.aa",
            1: "a@a.ab",
            25: "a@a.az",
            26: "a@a.ba",
            42: "a@a.bq",
            676: "a@b.aa",
            1_000: "a@b.mm",
            1_000_000: "F@d.ho",
            1_971_215: "~@9.zz",
            1_971_216: "aa@a.aa",
            2**32: "l0u@f.xw",
            2**64: "kPS=!Pst@q.qq",
        }
        for index, expected_value in examples.items():
            with self.subTest(index=index):
                self.assertEqual(fmt.unrank(index), expected_value)

    def test_six_character_addresses_fill_the_first_block_in_order(self) -> None:
        fmt = self.spec.factory()
        block = 36 * 26 * 26
        self.assertEqual(len(_ATEXT) * block, 1_971_216)
        # Top-level label varies fastest, then the label, then the local part.
        self.assertEqual(
            [fmt.unrank(index) for index in range(26)],
            [f"a@a.a{letter}" for letter in _LETTERS],
        )
        self.assertEqual(
            [fmt.unrank(index * 26 * 26) for index in range(36)],
            [f"a@{character}.aa" for character in _LABEL_START],
        )
        self.assertEqual(
            [fmt.unrank(index * block) for index in range(len(_ATEXT))],
            [f"{character}@a.aa" for character in _ATEXT],
        )
        self.assertEqual(fmt.unrank(len(_ATEXT) * block), "aa@a.aa")

    def test_representative_addresses_are_preserved_exactly(self) -> None:
        fmt = self.spec.factory()
        accepted = (
            "a@a.aa",
            "alice@example.com",
            "Alice.Smith+news@mail.example.co.uk",
            "user+tag@sub.example.com",
            "!#$%&'*+-/=?^_`{|}~@x.io",
            "first.middle.last@example.travel",
            "x@0-0.example",
            "a@" + "b" * 63 + ".cc",
            "a@b." + "c" * 63,
            "root@localhost.localdomain",
        )
        for value in accepted:
            with self.subTest(value=value):
                self.assertEqual(fmt.unrank(fmt.rank(value)), value)

    def test_rejects_non_member_strings(self) -> None:
        fmt = self.spec.factory()
        invalid = (
            "",
            "alice",
            "@example.com",
            "alice@",
            "a@localhost",
            "a@b.c",
            "a@b.c0m",
            "a@b.123",
            "a@Example.com",
            ".a@b.cc",
            "a.@b.cc",
            "a..b@b.cc",
            "a@b..cc",
            "a@.b.cc",
            "a@b.cc.",
            "a@-b.cc",
            "a@b-.cc",
            "a@b_c.dd",
            "a@" + "b" * 64 + ".cc",
            "a@b." + "c" * 64,
            '"a"@b.cc',
            "a@[192.0.2.1]",
            "Alice <a@b.cc>",
            "a b@b.cc",
            " a@b.cc",
            "a@b.cc ",
            "a@b@c.dd",
            "á@b.cc",
            "a@bü.cc",
            "a\n@b.cc",
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(FormatError):
                    fmt.rank(value)

    def test_rank_requires_a_string(self) -> None:
        fmt = self.spec.factory()
        for value in (None, b"a@b.cc", 123):
            with self.subTest(value=value):
                with self.assertRaisesRegex(TypeError, "value must be a string"):
                    fmt.rank(value)  # type: ignore[arg-type]

    def test_unrank_requires_a_non_negative_integer(self) -> None:
        fmt = self.spec.factory()
        with self.assertRaisesRegex(ValueError, "index must be non-negative"):
            fmt.unrank(-1)
        for index in (True, 1.0, "1", None):
            with self.subTest(index=index):
                with self.assertRaisesRegex(TypeError, "index must be an integer"):
                    fmt.unrank(index)  # type: ignore[arg-type]

    def test_round_trip_and_injectivity_across_boundaries(self) -> None:
        fmt = self.spec.factory()
        indices = (
            *range(200),
            *range(1_971_200, 1_971_240),
            10**9,
            10**12,
            10**15,
            2**100,
            10**50,
            10**100,
        )
        values = [fmt.unrank(index) for index in indices]
        self.assertEqual(len(values), len(set(values)))
        self.assertEqual([fmt.rank(value) for value in values], list(indices))

    def test_public_surface_is_minimal(self) -> None:
        fmt = self.spec.factory()
        self.assertEqual(repr(fmt), "email_address")
        public = {name for name in dir(fmt) if not name.startswith("_")}
        self.assertEqual(public, {"rank", "unrank", "cardinality"})


if __name__ == "__main__":
    unittest.main()
