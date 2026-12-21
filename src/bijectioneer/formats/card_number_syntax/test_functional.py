import unittest

from bijectioneer.formats import FormatError, _support
from bijectioneer.formats.card_number_syntax import CARDINALITY
from bijectioneer.formats.card_number_syntax.definition import SPEC


class TestCardNumberSyntax(_support.FormatFunctionalTests):
    spec = SPEC

    def test_readme_rank_examples(self) -> None:
        fmt = self.spec.factory()
        examples = {
            "4000000000000": 0,
            "4111111111111": 111_111_111_111,
            "30569309025904": 1_569_309_025_904,
            "378282246310005": 22_082_246_310_005,
            "4111111111111111": 734_911_111_111_111,
            "5500000000000004": 2_023_800_000_000_004,
            "6011111111111117": 2_123_911_111_111_117,
        }
        for value, expected_rank in examples.items():
            with self.subTest(value=value):
                self.assertEqual(fmt.rank(value), expected_rank)

    def test_readme_unrank_examples(self) -> None:
        fmt = self.spec.factory()
        examples = {
            0: "4000000000000",
            42: "4000000000042",
            1_000_000: "4000001000000",
            999_999_999_999: "4999999999999",
            10**12: "30000000000000",
            3_599_999_999_999: "38999999999999",
            3_600_000_000_000: "180000000000000",
            10**14: "2297200000000000",
            10**15: "4376200000000000",
            CARDINALITY - 1: "6599999999999999",
        }
        for index, expected_value in examples.items():
            with self.subTest(index=index):
                self.assertEqual(fmt.unrank(index), expected_value)

    def test_cardinality_is_exact(self) -> None:
        fmt = self.spec.factory()
        self.assertEqual(SPEC.cardinality, CARDINALITY)
        self.assertEqual(fmt.rank(fmt.unrank(CARDINALITY - 1)), CARDINALITY - 1)
        with self.assertRaises(FormatError):
            fmt.unrank(CARDINALITY)
        with self.assertRaises(FormatError):
            fmt.unrank(CARDINALITY * 10)
        with self.assertRaises(FormatError):
            fmt.unrank(10**5000)

    def test_length_blocks_match_the_documented_counts(self) -> None:
        fmt = self.spec.factory()
        boundaries = (
            (0, 13),
            (10**12 - 1, 13),
            (10**12, 14),
            (36 * 10**11 - 1, 14),
            (36 * 10**11, 15),
            (238 * 10**11 - 1, 15),
            (238 * 10**11, 16),
            (CARDINALITY - 1, 16),
        )
        for index, length in boundaries:
            with self.subTest(index=index):
                value = fmt.unrank(index)
                self.assertEqual(len(value), length)
                self.assertEqual(fmt.rank(value), index)

    def test_representative_numbers_of_every_brand_round_trip(self) -> None:
        fmt = self.spec.factory()
        accepted = (
            "4111111111111",
            "4111111111111111",
            "4000000000000",
            "4999999999999999",
            "5100000000000000",
            "5599999999999999",
            "2221000000000009",
            "2720999999999996",
            "340000000000000",
            "371449635398431",
            "30000000000000",
            "30569309025904",
            "36000000000000",
            "38520000023237",
            "6011111111111117",
            "6500000000000002",
            "3530111333300000",
            "3599999999999999",
            "213112345678901",
            "180012345678901",
        )
        for value in accepted:
            with self.subTest(value=value):
                self.assertEqual(fmt.unrank(fmt.rank(value)), value)

    def test_rejects_non_member_strings(self) -> None:
        fmt = self.spec.factory()
        invalid = (
            "",
            "4",
            "1234567890123456",
            "4111 1111 1111 1111",
            "4111-1111-1111-1111",
            "41111111111111111",
            "411111111111",
            "41111111111111",
            "411111111111111",
            "5600000000000000",
            "5000000000000000",
            "2220000000000000",
            "2721000000000000",
            "3400000000000000",
            "3000000000000000",
            "3060000000000000",
            "6012000000000000",
            "6400000000000000",
            "213112345678900x",
            "４１１１１１１１１１１１１１１１",
            " 4111111111111111",
            "4111111111111111\n",
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(FormatError):
                    fmt.rank(value)

    def test_mastercard_two_series_is_one_contiguous_range(self) -> None:
        fmt = self.spec.factory()
        first = fmt.rank("2221000000000000")
        for prefix in range(2221, 2721):
            with self.subTest(prefix=prefix):
                index = first + (prefix - 2221) * 10**12
                self.assertEqual(fmt.unrank(index), str(prefix) + "0" * 12)
                last = str(prefix) + "9" * 12
                self.assertEqual(fmt.rank(last), index + 10**12 - 1)

    def test_luhn_check_digit_is_not_enforced(self) -> None:
        fmt = self.spec.factory()
        ranks = {fmt.rank("411111111111111" + digit) for digit in "0123456789"}
        self.assertEqual(len(ranks), 10)
        self.assertEqual(max(ranks) - min(ranks), 9)

    def test_rank_requires_a_string(self) -> None:
        fmt = self.spec.factory()
        for value in (None, b"4000000000000", 4000000000000):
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
            *range(0, 20),
            *range(10**12 - 10, 10**12 + 10),
            *range(36 * 10**11 - 10, 36 * 10**11 + 10),
            *range(238 * 10**11 - 10, 238 * 10**11 + 10),
            *range(CARDINALITY - 10, CARDINALITY),
            10**9,
            10**15,
        )
        values = [fmt.unrank(index) for index in indices]
        self.assertEqual(len(values), len(set(values)))
        self.assertEqual([fmt.rank(value) for value in values], list(indices))

    def test_public_surface_is_minimal(self) -> None:
        fmt = self.spec.factory()
        self.assertEqual(repr(fmt), "card_number_syntax")
        public = {name for name in dir(fmt) if not name.startswith("_")}
        self.assertEqual(public, {"rank", "unrank", "cardinality"})


if __name__ == "__main__":
    unittest.main()
