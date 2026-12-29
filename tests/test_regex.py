"""Tests for the dependency-free regular-language backend."""

from __future__ import annotations

import concurrent.futures
import itertools
import re
import unittest
from unittest.mock import patch

import bijectioneer.regex as regex_module
from bijectioneer import Bijection, RankError, Regex
from bijectioneer.formats import FinitePrefix
from bijectioneer.regex import (
    RegexComplexityError,
    RegexError,
    RegexSyntaxError,
)


class TestRegexOrdering(unittest.TestCase):
    def test_binary_star_has_exact_shortlex_order(self) -> None:
        language = Regex("[ab]*", alphabet="ab")
        expected = [
            "",
            "a", "b",
            "aa", "ab", "ba", "bb",
            "aaa", "aab", "aba", "abb", "baa", "bab", "bba", "bbb",
        ]
        self.assertEqual([language.unrank(i) for i in range(len(expected))], expected)
        self.assertEqual([language.rank(value) for value in expected], list(range(15)))

    def test_supplied_alphabet_defines_lexicographic_order(self) -> None:
        language = Regex("[abc]{1,2}", alphabet="cba")
        expected = [
            "c", "b", "a",
            "cc", "cb", "ca", "bc", "bb", "ba", "ac", "ab", "aa",
        ]
        self.assertEqual([language.unrank(i) for i in range(12)], expected)

    def test_order_is_independent_of_alternative_order(self) -> None:
        first = Regex("b|a|aa", alphabet="ab")
        second = Regex("aa|a|b", alphabet="ab")
        self.assertEqual([first.unrank(i) for i in range(3)], ["a", "b", "aa"])
        self.assertEqual(
            [first.unrank(i) for i in range(3)],
            [second.unrank(i) for i in range(3)],
        )

    def test_overlapping_paths_are_deduplicated(self) -> None:
        examples = {
            "a|a": ["a"],
            "a*|a+": ["", "a", "aa", "aaa"],
            "(?:a|ab)|a(?:|b)": ["a", "ab"],
        }
        for pattern, expected_prefix in examples.items():
            with self.subTest(pattern=pattern):
                language = Regex(pattern, alphabet="ab")
                self.assertEqual(
                    [language.unrank(i) for i in range(len(expected_prefix))],
                    expected_prefix,
                )
                self.assertEqual(
                    [language.rank(value) for value in expected_prefix],
                    list(range(len(expected_prefix))),
                )

    def test_overlapping_classes_share_only_identical_destinations(self) -> None:
        language = Regex("[a-c]x|[b-d]y", alphabet="abcedxy")
        expected = ["ax", "bx", "by", "cx", "cy", "dy"]
        self.assertEqual(language.cardinality, len(expected))
        for index, value in enumerate(expected):
            self.assertEqual(language.unrank(index), value)
            self.assertEqual(language.rank(value), index)

    def test_values_with_unaccepted_lengths_are_skipped(self) -> None:
        language = Regex("a|bbb|cccc", alphabet="abc")
        self.assertEqual([language.unrank(i) for i in range(3)], ["a", "bbb", "cccc"])


class TestRegexConstructs(unittest.TestCase):
    def test_empty_pattern_and_empty_alternatives(self) -> None:
        for pattern in ("", "()", "(?:)", "|", "(?:|)"):
            with self.subTest(pattern=pattern):
                language = Regex(pattern, alphabet="ab")
                self.assertEqual(language.unrank(0), "")
                self.assertEqual(language.rank(""), 0)
                with self.assertRaises(RegexError):
                    language.unrank(1)

        language = Regex("a|", alphabet="a")
        self.assertEqual([language.unrank(0), language.unrank(1)], ["", "a"])

    def test_capturing_and_non_capturing_groups_have_same_language(self) -> None:
        capturing = Regex("(ab|c)+", alphabet="abc")
        non_capturing = Regex("(?:ab|c)+", alphabet="abc")
        self.assertEqual(
            [capturing.unrank(i) for i in range(50)],
            [non_capturing.unrank(i) for i in range(50)],
        )

    def test_character_classes_ranges_and_literals(self) -> None:
        language = Regex(r"[a-c0-2_\-\]]", alphabet="]-210_cba")
        self.assertEqual(
            [language.unrank(i) for i in range(9)],
            list("]-210_cba"),
        )

    def test_negated_class_and_dot_use_the_supplied_alphabet(self) -> None:
        with self.assertRaises(ValueError):
            Regex(".", alphabet="caba")

        negated = Regex("[^ab]", alphabet="dcab")
        dot = Regex(".", alphabet="dcab")
        self.assertEqual([negated.unrank(i) for i in range(2)], ["d", "c"])
        self.assertEqual([dot.unrank(i) for i in range(4)], list("dcab"))

    def test_ascii_shorthand_classes(self) -> None:
        alphabet = "aA_09- \t\n!"
        cases = {
            r"\d": "09",
            r"\w": "aA_09",
            r"\s": " \t\n",
            r"\D": "aA_- \t\n!",
            r"\W": "- \t\n!",
            r"\S": "aA_09-!",
        }
        for pattern, values in cases.items():
            with self.subTest(pattern=pattern):
                language = Regex(pattern, alphabet=alphabet)
                self.assertEqual(
                    [language.unrank(i) for i in range(len(values))], list(values)
                )

    def test_common_and_hexadecimal_escapes(self) -> None:
        language = Regex(
            r"\t\n\r\f\v\a\\\.\$\^\x61\u0062\U0001f40d",
            alphabet="\t\n\r\f\v\a\\.$^ab🐍",
        )
        value = "\t\n\r\f\v\a\\.$^ab🐍"
        self.assertEqual(language.unrank(0), value)
        self.assertEqual(language.rank(value), 0)

    def test_all_quantifier_forms(self) -> None:
        cases = {
            "a?": ["", "a"],
            "a*": ["", "a", "aa", "aaa"],
            "a+": ["a", "aa", "aaa", "aaaa"],
            "a{2}": ["aa"],
            "a{2,4}": ["aa", "aaa", "aaaa"],
            "a{2,}": ["aa", "aaa", "aaaa", "aaaaa"],
            "a{0}": [""],
            "a{0,0}": [""],
        }
        for pattern, expected_prefix in cases.items():
            with self.subTest(pattern=pattern):
                language = Regex(pattern, alphabet="a")
                self.assertEqual(
                    [language.unrank(i) for i in range(len(expected_prefix))],
                    expected_prefix,
                )

    def test_lazy_suffix_does_not_change_language_or_order(self) -> None:
        for greedy, lazy in (
            ("a?", "a??"),
            ("a*", "a*?"),
            ("a+", "a+?"),
            ("a{2}", "a{2}?"),
            ("a{1,3}", "a{1,3}?"),
            ("a{1,}", "a{1,}?"),
        ):
            with self.subTest(lazy=lazy):
                left = Regex(greedy, alphabet="a")
                right = Regex(lazy, alphabet="a")
                limit = 4 if ",}" in greedy or greedy[-1:] in "*+" else 2
                for index in range(limit):
                    try:
                        self.assertEqual(left.unrank(index), right.unrank(index))
                    except RegexError:
                        with self.assertRaises(RegexError):
                            right.unrank(index)

    def test_optional_outer_anchors_are_language_equivalent(self) -> None:
        plain = Regex(r"a\$|b", alphabet="ab$")
        anchored = Regex(r"^(?:a\$|b)$", alphabet="ab$")
        self.assertEqual(
            [plain.unrank(i) for i in range(2)],
            [anchored.unrank(i) for i in range(2)],
        )

    def test_default_alphabet_is_ascii(self) -> None:
        language = Regex(r"\x00|\x7f")
        self.assertEqual(language.unrank(0), "\x00")
        self.assertEqual(language.unrank(1), "\x7f")


class TestRegexFiniteLanguages(unittest.TestCase):
    def test_cardinality_counts_distinct_strings(self) -> None:
        language = Regex("a|[ab]{1,3}|aa", alphabet="ba")
        self.assertEqual(language.cardinality, 14)
        self.assertEqual(language.unrank(13), "aaa")
        with self.assertRaises(RegexError):
            language.unrank(14)

    def test_only_productive_cycles_make_a_language_infinite(self) -> None:
        self.assertIsNone(Regex("a*b", alphabet="ab").cardinality)
        self.assertEqual(Regex("a*[^ab]|b", alphabet="ab").cardinality, 1)

    def test_large_cardinality_and_exhaustion_need_no_length_table(self) -> None:
        language = Regex("[01]{1024}", alphabet="01")
        with patch.object(Regex, "_table", side_effect=AssertionError("built table")):
            self.assertEqual(language.cardinality, 2**1024)
            with self.assertRaises(RegexError):
                language.unrank(2**1024)

    def test_finite_prefix_respects_regex_capacity_at_construction(self) -> None:
        language = Regex("[ab]{1,2}")
        prefix = FinitePrefix(language, cardinality=6, identity=b"demo")
        self.assertEqual(prefix.unrank(5), "bb")
        with self.assertRaisesRegex(ValueError, "capacity"):
            FinitePrefix(language, cardinality=7, identity=b"demo")

    def test_finite_language_exhaustion(self) -> None:
        language = Regex("[ab]{0,2}", alphabet="ab")
        values = ["", "a", "b", "aa", "ab", "ba", "bb"]
        self.assertEqual(language.cardinality, len(values))
        self.assertEqual([language.unrank(i) for i in range(7)], values)
        with self.assertRaisesRegex(RegexError, "finite"):
            language.unrank(7)
        with self.assertRaisesRegex(RegexError, "finite"):
            language.unrank(10**100)

    def test_empty_language_exhausts_immediately(self) -> None:
        language = Regex(r"[^\s\S]", alphabet="ab")
        self.assertEqual(language.cardinality, 0)
        with self.assertRaises(RegexError):
            language.unrank(0)
        for value in ("", "a", "b"):
            with self.subTest(value=value), self.assertRaises(RegexError):
                language.rank(value)

    def test_epsilon_inside_unbounded_repeat_is_still_finite(self) -> None:
        for pattern in ("(?:)*", "(?:)+", "(?:a{0})*"):
            with self.subTest(pattern=pattern):
                language = Regex(pattern, alphabet="a")
                self.assertEqual(language.cardinality, 1)
                self.assertEqual(language.unrank(0), "")
                with self.assertRaises(RegexError):
                    language.unrank(1)


class TestRegexValidation(unittest.TestCase):
    def test_public_exports_are_exact(self) -> None:
        self.assertEqual(
            regex_module.__all__,
            ["Regex", "RegexComplexityError", "RegexError", "RegexSyntaxError"],
        )

    def test_pattern_must_be_a_string(self) -> None:
        for pattern in (None, b"a", 1, True):
            with self.subTest(pattern=pattern), self.assertRaises(TypeError):
                Regex(pattern)  # type: ignore[arg-type]

    def test_alphabet_validation(self) -> None:
        with self.assertRaises(TypeError):
            Regex("a", alphabet=1)  # type: ignore[arg-type]
        for alphabet in (["a", "bc"], ["a", 1], [None]):
            with self.subTest(alphabet=alphabet), self.assertRaises(TypeError):
                Regex("a", alphabet=alphabet)  # type: ignore[arg-type]
        for duplicate in ("aa", ["a", "a"]):
            with self.subTest(alphabet=duplicate), self.assertRaises(ValueError):
                Regex("a", alphabet=duplicate)

    def test_unordered_alphabets_are_rejected(self) -> None:
        for alphabet in ({"a", "b"}, frozenset("ab"), {"a": 1, "b": 2}.keys()):
            with self.subTest(alphabet=alphabet), self.assertRaisesRegex(
                TypeError, "ordered"
            ):
                Regex(".", alphabet=alphabet)

    def test_any_character_iterable_can_supply_an_alphabet(self) -> None:
        language = Regex(".", alphabet=(value for value in "🐍λa"))
        self.assertEqual(
            [language.unrank(i) for i in range(3)], ["🐍", "λ", "a"]
        )

    def test_explicit_literals_must_belong_to_the_alphabet(self) -> None:
        for pattern in ("x|a", r"\x78|a", "[xa]", r"[\x78a]"):
            with self.subTest(pattern=pattern), self.assertRaisesRegex(
                RegexSyntaxError, "not in the alphabet"
            ):
                Regex(pattern, alphabet="a")

    def test_class_ranges_are_intersected_with_the_alphabet(self) -> None:
        language = Regex("[a-z]+", alphabet="cba")
        self.assertEqual(
            [language.unrank(i) for i in range(12)],
            ["c", "b", "a", "cc", "cb", "ca", "bc", "bb", "ba", "ac", "ab", "aa"],
        )

    def test_invalid_patterns_raise_syntax_error(self) -> None:
        malformed = [
            "(", ")", "a)", "(a", "[", "[]", "[abc", "[z-a]",
            r"[\d-a]",
            "*", "+", "?", "{1}", "a{}", "a{,2}", "a{2", "a{2,x}",
            "a{²}", "a{1,²}", "a{1²}", "a{1,2²}",
            "a{3,2}", "a{10001}", "a**", "a++", "a?*", "a{2}+",
            "\\", r"\q", r"\1", r"\8", r"\b",
            "(?=a)", "(?!a)", "(?<=a)", "(?P<name>a)", "(?i:a)",
            "a^", "$a", "a$b", "^^a$", "^a$$",
        ]
        for pattern in malformed:
            with self.subTest(pattern=pattern), self.assertRaises(RegexSyntaxError):
                Regex(pattern)

    def test_repeat_counts_accept_decimal_digits(self) -> None:
        language = Regex("a{０１,２}")
        self.assertEqual([language.unrank(i) for i in range(2)], ["a", "aa"])

    def test_rank_requires_a_string_and_full_match(self) -> None:
        language = Regex("ab?", alphabet="ab")
        for value in (None, b"a", 1, True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                language.rank(value)  # type: ignore[arg-type]
        for nonmember in ("", "b", "aa", "abb", " a"):
            with self.subTest(value=nonmember), self.assertRaises(RegexError):
                language.rank(nonmember)

    def test_unrank_requires_an_exact_nonnegative_integer(self) -> None:
        language = Regex("a*", alphabet="a")
        for index in (True, False, 0.0, "0", None):
            with self.subTest(index=index), self.assertRaises(TypeError):
                language.unrank(index)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            language.unrank(-1)

    def test_error_hierarchy(self) -> None:
        self.assertTrue(issubclass(RegexError, RankError))
        self.assertTrue(issubclass(RegexSyntaxError, ValueError))
        self.assertTrue(issubclass(RegexComplexityError, RegexSyntaxError))


class TestRegexComplexityLimits(unittest.TestCase):
    def test_pattern_length_is_bounded_before_parsing(self) -> None:
        with self.assertRaisesRegex(RegexComplexityError, "4096 characters"):
            Regex("a" * 4_097, alphabet="a")

    def test_group_nesting_is_bounded(self) -> None:
        pattern = "(" * 65 + "a" + ")" * 65
        with self.assertRaisesRegex(RegexComplexityError, "nesting exceeds 64"):
            Regex(pattern, alphabet="a")

    def test_alphabet_size_is_bounded_while_consuming_iterable(self) -> None:
        alphabet = (chr(0x1000 + index) for index in range(1_025))
        with self.assertRaisesRegex(RegexComplexityError, "1024 characters"):
            Regex(".", alphabet=alphabet)

    def test_nfa_size_is_bounded_during_repetition_expansion(self) -> None:
        with self.assertRaisesRegex(RegexComplexityError, "8192 states"):
            Regex("a{4096}", alphabet="a")

    def test_exponential_determinization_is_bounded_promptly(self) -> None:
        # Tracking the 12th character from the end needs over 4,096 DFA states.
        with self.assertRaisesRegex(RegexComplexityError, "4096 states"):
            Regex("[ab]*a[ab]{11}", alphabet="ab")

    def test_dfa_transition_table_is_bounded(self) -> None:
        # The work limit may stop compilation before the table limit.
        with self.assertRaises(RegexComplexityError):
            Regex("[ab]*a[ab]{10}")

    def test_determinization_work_is_bounded_below_table_limits(self) -> None:
        # Scanning large NFA subsets used to take seconds even with only
        # 1,001 DFA states and 52,052 transition cells.
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        with self.assertRaisesRegex(RegexComplexityError, "5000000 work units"):
            Regex("(?:[A-Za-z]?){1000}", alphabet=alphabet)

    def test_shared_closures_still_charge_work_per_character(self) -> None:
        # Three characters, two states and one edge give nine work units.
        with patch.object(regex_module, "_MAX_DETERMINIZATION_WORK", 9):
            self.assertEqual(Regex("[abc]", alphabet="abc").cardinality, 3)
        with patch.object(regex_module, "_MAX_DETERMINIZATION_WORK", 8):
            with self.assertRaisesRegex(RegexComplexityError, "8 work units"):
                Regex("[abc]", alphabet="abc")

    def test_builtin_regex_presets_compile_within_the_work_budget(self) -> None:
        from bijectioneer.formats import card_number_syntax, email_address

        presets = (card_number_syntax, email_address)
        for preset in presets:
            with self.subTest(preset=repr(preset)):
                value = preset.unrank(0)
                self.assertEqual(preset.rank(value), 0)

    def test_cross_row_closure_cache_is_deterministic_and_bounded(self) -> None:
        pattern = "[ab]*a[ab]{6}"
        closure = regex_module._epsilon_closure
        call_counts: dict[int, int] = {}
        compiled: dict[int, Regex] = {}
        for cap in (0, 2, regex_module._MAX_CLOSURE_CACHE_ENTRIES):
            calls = 0

            def counting_closure(*args: object, **kwargs: object) -> frozenset[int]:
                nonlocal calls
                calls += 1
                return closure(*args, **kwargs)  # type: ignore[arg-type]

            with (
                patch.object(regex_module, "_MAX_CLOSURE_CACHE_ENTRIES", cap),
                patch.object(regex_module, "_epsilon_closure", side_effect=counting_closure),
            ):
                compiled[cap] = Regex(pattern, alphabet="ab")
            call_counts[cap] = calls

        baseline = compiled[0]
        cached = compiled[regex_module._MAX_CLOSURE_CACHE_ENTRIES]
        for cap in (2, regex_module._MAX_CLOSURE_CACHE_ENTRIES):
            self.assertEqual(compiled[cap]._transitions, baseline._transitions)
            self.assertEqual(compiled[cap]._accepting, baseline._accepting)
            self.assertEqual(
                [compiled[cap].unrank(i) for i in range(40)],
                [baseline.unrank(i) for i in range(40)],
            )
        self.assertLess(call_counts[regex_module._MAX_CLOSURE_CACHE_ENTRIES], call_counts[0])
        self.assertLess(call_counts[2], call_counts[0])
        self.assertEqual(cached.rank(cached.unrank(1234)), 1234)

        with patch.object(regex_module, "_MAX_DFA_TRANSITION_CELLS", 8):
            with self.assertRaisesRegex(RegexComplexityError, "8 transition cells"):
                Regex(pattern, alphabet="ab")

    def test_grouped_bounds_and_tables_match_sparse_edges(self) -> None:
        wide = "".join(chr(0x0400 + i) for i in range(1024))
        cases = (
            (r"[a-z][a-z0-9]{2,15}", None, 16),
            (".*", None, 16),
            (".*", wide, 8),
            (f"[{wide[0]}-{wide[25]}]*.{{0,3}}", wide, 8),
            (r"[^\s\S]", None, 4),
        )
        for pattern, alphabet, length in cases:
            with self.subTest(pattern=pattern, wide=alphabet is not None):
                rx = Regex(pattern) if alphabet is None else Regex(pattern, alphabet=alphabet)
                for row, grouped_row in zip(rx._transitions, rx._grouped, strict=True):
                    expected: dict[int, int] = {}
                    for destination in row:
                        if destination >= 0:
                            expected[destination] = expected.get(destination, 0) + 1
                    self.assertEqual(dict(grouped_row), expected)
                    self.assertEqual(len(grouped_row), len(expected))
                # Verify _table matches summing over ungrouped _sparse edges.
                rows, totals = rx._table(length)
                expected_rows = [rows[0]]
                expected_totals = [rows[0][0]]
                for _ in range(length):
                    previous = expected_rows[-1]
                    next_row = tuple(
                        sum(previous[destination] for _, destination in edges)
                        for edges in rx._sparse
                    )
                    expected_rows.append(next_row)
                    expected_totals.append(expected_totals[-1] + next_row[0])
                self.assertEqual(rows, tuple(expected_rows))
                self.assertEqual(totals, tuple(expected_totals))
                self.assertEqual(
                    regex_module._language_bounds(rx._transitions, rx._accepting),
                    (rx._maximum_length, rx._cardinality),
                )


class TestRegexRoundTrips(unittest.TestCase):
    def test_against_brute_force_fullmatch(self) -> None:
        patterns = [
            "[abc]*",
            "a(?:b|c)*",
            "(?:ab|ba)+",
            "[^c]{1,3}",
            "a?b?c?",
            "(?:a|bc){0,3}",
            "[a-c]{2,4}",
            "(?:aa|a)*",
        ]
        alphabet = "abc"
        candidates = [
            "".join(letters)
            for length in range(6)
            for letters in itertools.product(alphabet, repeat=length)
        ]
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                expected = [
                    value for value in candidates if re.fullmatch(pattern, value)
                ]
                language = Regex(pattern, alphabet=alphabet)
                actual = [language.unrank(index) for index in range(len(expected))]
                self.assertEqual(actual, expected)
                self.assertEqual(
                    [language.rank(value) for value in actual],
                    list(range(len(actual))),
                )

    def test_large_dense_prefix(self) -> None:
        language = Regex("[01]*", alphabet="01")
        for index in list(range(2_000)) + [10_000, 1_000_000]:
            with self.subTest(index=index):
                value = language.unrank(index)
                self.assertEqual(language.rank(value), index)

    def test_long_operations_do_not_permanently_grow_count_tables(self) -> None:
        language = Regex("[01]*", alphabet="01")
        over_length = language._cache_length_limit + 64
        index = (1 << over_length) - 1
        value = language.unrank(index)
        self.assertEqual(value, "0" * over_length)
        self.assertEqual(language.rank(value), index)
        self.assertEqual(len(language._state[0]), 1)

    def test_counting_table_is_memoized_within_the_cap(self) -> None:
        language = Regex("[01]*", alphabet="01")
        cap = language._cache_length_limit
        self.assertGreaterEqual(cap, regex_module._MIN_CACHED_LENGTH)
        language.unrank(10 ** 30)
        cached = len(language._state[0])
        self.assertGreater(cached, 1)
        self.assertLessEqual(cached, cap + 1)
        for index in range(2_000):
            language.unrank(index)
        self.assertEqual(len(language._state[0]), cached)
        # Longer values still round-trip without growing the cache.
        over_length = cap + 200
        long_index = (1 << over_length) - 1
        self.assertEqual(language.rank(language.unrank(long_index)), long_index)
        self.assertLessEqual(len(language._state[0]), cap + 1)

    def test_overlong_finite_nonmember_does_not_build_counting_tables(self) -> None:
        language = Regex("[01]{4}", alphabet="01")
        with (
            patch.object(Regex, "_table", side_effect=AssertionError("built counting tables")),
            self.assertRaises(RegexError),
        ):
            language.rank("0" * 100_000)

    def test_bijection_protocol(self) -> None:
        language = Regex("[xy]+", alphabet="xy")
        self.assertIsInstance(language, Bijection)

    def test_shared_instance_is_thread_safe(self) -> None:
        language = Regex("(?:ab|ba|c)*", alphabet="abc")

        def round_trip(index: int) -> tuple[int, str]:
            value = language.unrank(index)
            return language.rank(value), value

        indices = list(range(500)) * 4
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
            results = list(executor.map(round_trip, indices))
        self.assertEqual([result for result, _ in results], indices)

    def test_repr_and_properties(self) -> None:
        default = Regex("a+")
        custom = Regex("a+", alphabet="a")
        self.assertEqual(default.pattern, "a+")
        self.assertEqual(custom.alphabet, "a")
        self.assertEqual(repr(default), "Regex('a+')")
        self.assertEqual(repr(custom), "Regex('a+', alphabet='a')")


if __name__ == "__main__":
    unittest.main(verbosity=2)
