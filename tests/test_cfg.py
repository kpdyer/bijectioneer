"""Tests for the public context-free-language facade."""

from __future__ import annotations

import concurrent.futures
import unittest

import bijectioneer.cfg as cfg_module
from bijectioneer import Bijection, RankError, UnambiguousCfg
from bijectioneer.cfg import CfgError, CfgSyntaxError


class TestCfgOrdering(unittest.TestCase):
    def test_binary_language_uses_shortlex_order(self) -> None:
        language = UnambiguousCfg('word : "a" | "b" | "a" word | "b" word')
        expected = [
            "a",
            "b",
            "aa",
            "ab",
            "ba",
            "bb",
            "aaa",
            "aab",
            "aba",
            "abb",
        ]
        self.assertEqual([language.unrank(i) for i in range(10)], expected)
        self.assertEqual([language.rank(value) for value in expected], list(range(10)))

    def test_production_and_weight_order_are_explicit(self) -> None:
        language = UnambiguousCfg(
            '''
            %weight tokens
            value : "first"@3 | "second" | "third"@2
            '''
        )
        self.assertEqual(
            [language.unrank(i) for i in range(3)],
            ["second", "third", "first"],
        )

    def test_initial_empty_rule_is_an_alternative_when_redeclared(self) -> None:
        language = UnambiguousCfg('word :\nword : "x" word')
        for index, word in enumerate(["", "x", "xx"]):
            self.assertEqual(language.unrank(index), word)
            self.assertEqual(language.rank(word), index)

        with self.assertRaises(CfgSyntaxError):
            UnambiguousCfg("word :\nword :")

    def test_shared_suffixes_preserve_text_weights_and_order(self) -> None:
        language = UnambiguousCfg(
            '''
            start : "A" ":" x "-" ">" y "!" "?"
                  | "B" ":" x "-" ">" y "!" "?"
                  | "C" ":" x "-"@0 ">" y "!" "?"
                  | "D" ":" x "-" ">" z "!" "?"
            x : "x"
            y : "y"
            z : "z"
            '''
        )
        expected = ["C:x->y!?", "A:x->y!?", "B:x->y!?", "D:x->z!?"]
        for index, value in enumerate(expected):
            self.assertEqual(language.unrank(index), value)
            self.assertEqual(language.rank(value), index)

    def test_three_small_cfg_shapes_round_trip(self) -> None:
        languages = (
            UnambiguousCfg('expr : "x" | "(" expr "+" expr ")"'),
            UnambiguousCfg('list : "[]" | "[" items "]"\nitems : "x" | "x," items'),
            UnambiguousCfg('tag : "<p>" text "</p>"\ntext : "a" | "b" | "a" text'),
        )
        for language in languages:
            for index in range(80):
                with self.subTest(language=repr(language), index=index):
                    value = language.unrank(index)
                    self.assertEqual(language.rank(value), index)


class TestCfgCounting(unittest.TestCase):
    def test_inclusive_counts_match_rank_boundaries(self) -> None:
        pairs = UnambiguousCfg('s : "" | "(" s ")" s', max_weight=8)
        self.assertEqual(pairs.count_up_to(max_weight=8), 23)
        for weight, count in enumerate([1, 1, 2, 2, 4, 4, 9, 9, 23]):
            with self.subTest(weight=weight):
                self.assertEqual(pairs.count_up_to(weight), count)
                self.assertLessEqual(len(pairs.unrank(count - 1)), weight)
                if count < 23:
                    self.assertGreater(len(pairs.unrank(count)), weight)
        with self.assertRaises(CfgError):
            pairs.unrank(23)

    def test_counts_follow_terminal_weights(self) -> None:
        language = UnambiguousCfg('%weight tokens\ns : "free"@0 | "abc" | "x"@3')
        self.assertEqual(language.count_up_to(0), 1)
        self.assertEqual(language.count_up_to(1), 2)
        self.assertEqual(language.count_up_to(2), 2)
        self.assertEqual(language.count_up_to(200_000), 3)

    def test_zero_and_large_counts(self) -> None:
        empty = UnambiguousCfg('s : "x" s')
        self.assertEqual(empty.count_up_to(100), 0)
        binary = UnambiguousCfg('s : "a" | "b" | "a" s | "b" s')
        self.assertEqual(binary.count_up_to(0), 0)
        self.assertEqual(binary.count_up_to(100), 2**101 - 2)

    def test_bound_validation(self) -> None:
        language = UnambiguousCfg('s : "x"', max_weight=1)
        for bound in (None, "1", 1.0, True):
            with self.subTest(bound=bound), self.assertRaises(TypeError):
                language.count_up_to(bound)  # type: ignore[arg-type]
        for bound in (-1, 2):
            with self.subTest(bound=bound), self.assertRaises(ValueError):
                language.count_up_to(bound)


class TestCfgAPI(unittest.TestCase):
    def test_public_exports_and_protocol(self) -> None:
        self.assertEqual(
            cfg_module.__all__, ["UnambiguousCfg", "CfgError", "CfgSyntaxError"]
        )
        language = UnambiguousCfg('value : "yes" | "no"', max_weight=10)
        self.assertIsInstance(language, Bijection)
        self.assertEqual(language.rank(language.unrank(0)), 0)
        self.assertTrue(issubclass(CfgError, RankError))
        self.assertTrue(issubclass(CfgSyntaxError, ValueError))

    def test_repr_and_minimal_surface(self) -> None:
        language = UnambiguousCfg('answer : "yes" | "no"', max_weight=42)
        self.assertEqual(
            repr(language), "UnambiguousCfg(start='answer', max_weight=42)"
        )
        public = {name for name in dir(language) if not name.startswith("_")}
        self.assertEqual(public, {"count_up_to", "rank", "unrank"})

    def test_invalid_grammar_and_nonmembers(self) -> None:
        with self.assertRaises(CfgSyntaxError):
            UnambiguousCfg('not a rule')

        language = UnambiguousCfg('value : "yes" | "no"', max_weight=10)
        with self.assertRaises(CfgError):
            language.rank("maybe")
        with self.assertRaises(CfgError):
            language.unrank(2)

    def test_ill_founded_grammar_fails_at_construction(self) -> None:
        with self.assertRaisesRegex(CfgSyntaxError, "recurse without consuming weight"):
            UnambiguousCfg('value : value "b" | "x"')

    def test_weight_limit_applies_in_both_directions(self) -> None:
        language = UnambiguousCfg('word : "abc"@1 | "x"@2', max_weight=1)
        self.assertEqual(language.unrank(0), "abc")
        self.assertEqual(language.rank("abc"), 0)
        with self.assertRaises(CfgError):
            language.rank("x")
        with self.assertRaises(CfgError):
            language.unrank(1)

    def test_huge_out_of_range_index_raises_domain_error(self) -> None:
        language = UnambiguousCfg('word : "x"')
        with self.assertRaises(CfgError):
            language.unrank(1 << 15_000)

    def test_input_validation(self) -> None:
        language = UnambiguousCfg('value : "x"')
        for value in (None, b"x", 1, True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                language.rank(value)  # type: ignore[arg-type]
        for index in (None, "0", 0.0, True):
            with self.subTest(index=index), self.assertRaises(TypeError):
                language.unrank(index)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            language.unrank(-1)

    def test_shared_instance_is_thread_safe(self) -> None:
        language = UnambiguousCfg('word : "a" | "b" | "a" word | "b" word')
        indices = list(range(160)) * 3

        def round_trip(index: int) -> int:
            return language.rank(language.unrank(index))

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(list(executor.map(round_trip, indices)), indices)


if __name__ == "__main__":
    unittest.main(verbosity=2)
