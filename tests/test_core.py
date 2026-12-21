"""Test grammar ranking and the C++ format."""

from __future__ import annotations

import concurrent.futures
import itertools
import os
import tempfile
import unittest
from pathlib import Path

import bijectioneer
import bijectioneer.formats.cpp as cpp_module
from bijectioneer import Bijection, Regex, UnambiguousCfg
from bijectioneer._grammar import (
    Grammar,
    GrammarError,
    IllFoundedGrammar,
    LimitExceeded,
    NotInLanguage,
)
from bijectioneer.formats.cpp import Cpp, CppError


BINARY = '''
word : "a" | "b" | "a" word | "b" word
'''

UNARY = '''
word : "1" | "1" word
'''


class TestPublicAPI(unittest.TestCase):
    def test_release_version(self) -> None:
        self.assertRegex(bijectioneer.__version__, r"^\d+\.\d+\.\d+$")

    def test_documented_names_are_exported(self) -> None:
        self.assertEqual(
            set(bijectioneer.__all__),
            {"Bijection", "RankError", "Regex", "UnambiguousCfg"},
        )
        self.assertFalse(hasattr(bijectioneer, "Grammar"))

    def test_public_engines_implement_the_protocol(self) -> None:
        for language in (Regex("[ab]"), UnambiguousCfg('s : "a" | "b"')):
            with self.subTest(language=language):
                self.assertIsInstance(language, Bijection)
                self.assertEqual(language.rank("b"), 1)
                self.assertEqual(language.unrank(1), "b")

    def test_structural_backend_protocol(self) -> None:
        class Tens:
            def rank(self, value: int, /) -> int:
                if value % 10:
                    raise ValueError("not a multiple of ten")
                return value // 10

            def unrank(self, index: int, /) -> int:
                return index * 10

        backend: Bijection[int] = Tens()
        self.assertIsInstance(backend, Bijection)
        self.assertEqual(backend.rank(70), 7)
        self.assertEqual(backend.unrank(7), 70)


class TestExactOrdering(unittest.TestCase):
    def test_binary_language_known_prefix(self) -> None:
        grammar = Grammar.from_text(BINARY)
        expected = [
            "a", "b",
            "aa", "ab", "ba", "bb",
            "aaa", "aab", "aba", "abb", "baa", "bab", "bba", "bbb",
        ]
        self.assertEqual(list(grammar.iter_strings(len(expected))), expected)

    def test_all_binary_strings_through_length_eight(self) -> None:
        grammar = Grammar.from_text(BINARY)
        checked = 0
        for length in range(1, 9):
            for letters in itertools.product("ab", repeat=length):
                value = "".join(letters)
                offset = int(value.translate(str.maketrans({"a": "0", "b": "1"})), 2)
                expected_rank = (2**length - 2) + offset
                with self.subTest(value=value):
                    self.assertEqual(grammar.rank(value), expected_rank)
                    self.assertEqual(grammar.unrank(expected_rank), value)
                checked += 1
        self.assertEqual(checked, 510)

    def test_unary_language(self) -> None:
        grammar = Grammar.from_text(UNARY)
        for length in range(1, 41):
            value = "1" * length
            with self.subTest(length=length):
                self.assertEqual(grammar.rank(value), length - 1)
                self.assertEqual(grammar.unrank(length - 1), value)

    def test_production_order_breaks_equal_weight_ties(self) -> None:
        grammar = Grammar.from_text('value : "b" | "a"')
        self.assertEqual(list(grammar.iter_strings(2)), ["b", "a"])

    def test_weight_precedes_production_order(self) -> None:
        grammar = Grammar.from_text('value : "zz" | "a"')
        self.assertEqual(list(grammar.iter_strings(2)), ["a", "zz"])

    def test_cartesian_product_order(self) -> None:
        grammar = Grammar.from_text('''
        pair : letter digit
        letter : "a" | "b"
        digit : "0" | "1"
        ''')
        self.assertEqual(list(grammar.iter_strings(4)), ["a0", "a1", "b0", "b1"])

    def test_child_weight_splits_are_left_to_right(self) -> None:
        grammar = Grammar.from_text('''
        pair : left right
        left : "a" | "aa"
        right : "b" | "bb"
        ''')
        self.assertEqual(list(grammar.iter_strings(4)), ["ab", "abb", "aab", "aabb"])

    def test_epsilon_and_right_recursion(self) -> None:
        grammar = Grammar.from_text('''
        many_x :
               | "x" many_x
        ''')
        self.assertEqual(list(grammar.iter_strings(6)), ["", "x", "xx", "xxx", "xxxx", "xxxxx"])

    def test_finite_language(self) -> None:
        grammar = Grammar.from_text('animal : "cat" | "dog" | "owl"')
        self.assertEqual(list(grammar.iter_strings(3)), ["cat", "dog", "owl"])
        self.assertEqual([grammar.rank(x) for x in ("cat", "dog", "owl")], [0, 1, 2])


class TestCounting(unittest.TestCase):
    def test_binary_counts_are_powers_of_two(self) -> None:
        grammar = Grammar.from_text(BINARY)
        self.assertEqual(grammar.count_strings(0), 0)
        for weight in range(1, 10):
            with self.subTest(weight=weight):
                self.assertEqual(grammar.count_strings(weight), 2**weight)

    def test_unary_counts_are_one(self) -> None:
        grammar = Grammar.from_text(UNARY)
        self.assertEqual(grammar.count_strings(0), 0)
        for weight in range(1, 20):
            self.assertEqual(grammar.count_strings(weight), 1)

    def test_epsilon_has_weight_zero(self) -> None:
        grammar = Grammar.from_text('value : | "x"')
        self.assertEqual(grammar.count_strings(0), 1)
        self.assertEqual(grammar.count_strings(1), 1)
        self.assertEqual(grammar.count_strings(2), 0)

    def test_cartesian_product_count(self) -> None:
        grammar = Grammar.from_text('''
        pair : left right
        left : "a" | "b" | "c"
        right : "0" | "1"
        ''')
        self.assertEqual(grammar.count_strings(2), 6)


class TestWeights(unittest.TestCase):
    def test_character_weight_is_default(self) -> None:
        grammar = Grammar.from_text('value : "x" | "yy" | "x" value')
        self.assertEqual(list(grammar.iter_strings(3)), ["x", "yy", "xx"])

    def test_token_weight_counts_terminals(self) -> None:
        grammar = Grammar.from_text('''
        %weight tokens
        value : "a long token" | "x" | "x" value
        ''')
        self.assertEqual(grammar.count_strings(1), 2)
        self.assertEqual(grammar.unrank(0), "a long token")
        self.assertEqual(grammar.unrank(1), "x")
        self.assertEqual(grammar.unrank(2), "xa long token")

    def test_pinned_weight_reorders_values(self) -> None:
        grammar = Grammar.from_text('''
        %weight tokens
        value : "first"@3 | "second" | "third"@2
        ''')
        self.assertEqual(list(grammar.iter_strings(3)), ["second", "third", "first"])

    def test_weight_changes_order_not_membership(self) -> None:
        plain = Grammar.from_text('value : "xx" | "y"')
        pinned = Grammar.from_text('value : "xx"@1 | "y"@2')
        self.assertEqual({plain.unrank(0), plain.unrank(1)}, {"xx", "y"})
        self.assertEqual({pinned.unrank(0), pinned.unrank(1)}, {"xx", "y"})
        self.assertNotEqual(plain.unrank(0), pinned.unrank(0))

    def test_zero_weight_terminal_in_a_finite_grammar(self) -> None:
        grammar = Grammar.from_text('value : "free"@0 | "x"')
        self.assertEqual(grammar.count_strings(0), 1)
        self.assertEqual(grammar.unrank(0), "free")


class TestGrammarParsing(unittest.TestCase):
    def test_long_production_does_not_use_the_python_call_stack(self) -> None:
        width = 1_200
        grammar = Grammar.from_text(
            'word : ' + ' '.join(['letter'] * width) + '\nletter : "x"@0',
            max_weight=0,
        )
        value = "x" * width
        self.assertEqual(grammar.count_strings(0), 1)
        self.assertEqual(grammar.unrank(0), value)
        self.assertEqual(grammar.rank(value), 0)

    def test_first_rule_is_start_symbol(self) -> None:
        grammar = Grammar.from_text('first : "a"\nsecond : "b"')
        self.assertEqual(grammar.start, "first")

    def test_equals_is_accepted(self) -> None:
        grammar = Grammar.from_text('answer = "yes" | "no"')
        self.assertEqual(list(grammar.iter_strings(2)), ["no", "yes"])

    def test_continuation_lines(self) -> None:
        grammar = Grammar.from_text('''
        value : "a"
              | "b"
              | "c"
        ''')
        self.assertEqual(list(grammar.iter_strings(3)), ["a", "b", "c"])

    def test_repeated_rule_declarations_are_combined(self) -> None:
        grammar = Grammar.from_text('value : "a"\nvalue : "b"')
        self.assertEqual(list(grammar.iter_strings(2)), ["a", "b"])

    def test_full_line_comments_and_blank_lines(self) -> None:
        grammar = Grammar.from_text('''
        # A comment

        value : "ok"
        ''')
        self.assertEqual(grammar.unrank(0), "ok")

    def test_all_supported_escapes(self) -> None:
        grammar = Grammar.from_text(r'value : "a\n\t\r\"\\b"')
        self.assertEqual(grammar.unrank(0), "a\n\t\r\"\\b")

    def test_quoted_pipe_is_a_terminal(self) -> None:
        grammar = Grammar.from_text('value : "left|right" | "other"')
        self.assertEqual(grammar.rank("left|right"), 1)
        self.assertEqual(grammar.unrank(1), "left|right")

    def test_unicode_terminals(self) -> None:
        grammar = Grammar.from_text('value : "λ" | "🐍" | "café"')
        self.assertEqual(list(grammar.iter_strings(3)), ["λ", "🐍", "café"])

    def test_identifier_underscores_and_digits(self) -> None:
        grammar = Grammar.from_text('start_1 : item_2\nitem_2 : "x"')
        self.assertEqual(grammar.unrank(0), "x")

    def test_malformed_grammars_raise_grammar_error(self) -> None:
        malformed = [
            "",
            '| "x"',
            'not a rule',
            '%unknown value\nS : "x"',
            'S : "unterminated',
            'S : missing',
            'S : "x"@nope',
            'S : "x"@-1',
            r'S : "bad\qescape"',
            'S : "x"\n%weight tokens',
        ]
        for text in malformed:
            with self.subTest(text=text), self.assertRaises(GrammarError):
                Grammar.from_text(text)

    def test_obvious_duplicate_alternative_is_rejected(self) -> None:
        with self.assertRaises(GrammarError):
            Grammar.from_text('value : "x" | "x"')

    def test_rules_are_read_only(self) -> None:
        grammar = Grammar.from_text('value : "x"')
        with self.assertRaises(TypeError):
            grammar.rules["value"] = ()  # type: ignore[index]


class TestRoundTrips(unittest.TestCase):
    def assert_round_trips(self, backend: Bijection[str], indices) -> None:
        seen: set[str] = set()
        for index in indices:
            value = backend.unrank(index)
            with self.subTest(index=index, value=value[:40]):
                self.assertEqual(backend.rank(value), index)
                self.assertNotIn(value, seen)
            seen.add(value)

    def test_dense_recursive_language(self) -> None:
        self.assert_round_trips(Grammar.from_text(BINARY), range(400))

    def test_shared_grammar_is_safe_across_threads(self) -> None:
        grammar = Grammar.from_text(BINARY)

        def round_trip(index: int) -> tuple[int, str]:
            value = grammar.unrank(index)
            return grammar.rank(value), value

        indices = list(range(160)) * 3
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(round_trip, indices))
        self.assertEqual([found for found, _ in results], indices)

    def test_weighted_cpp_grammar(self) -> None:
        cpp = Cpp()
        self.assert_round_trips(
            cpp,
            list(range(40)) + [42, 238, 754, 5_704, 140_308, 5_192_227],
        )

    def test_long_repetition_without_helper_chunk_rules(self) -> None:
        grammar = Grammar.from_text('items : "x" | "x," items')
        value = "x," * 4_999 + "x"
        self.assertEqual(grammar.unrank(grammar.rank(value)), value)

    def test_deeply_nested_value(self) -> None:
        grammar = Grammar.from_text('expr : "x" | "(" expr "+" expr ")"')
        value = "x"
        for _ in range(500):
            value = "(" + value + "+x)"
        self.assertEqual(grammar.unrank(grammar.rank(value)), value)


class TestCppBackend(unittest.TestCase):
    def test_cpp_public_exports_are_exact(self) -> None:
        self.assertEqual(cpp_module.__all__, ["Cpp", "CppError"])

    def test_cpp_is_a_generic_bijection(self) -> None:
        cpp = Cpp()
        self.assertIsInstance(cpp, Bijection)
        source = cpp.unrank(42)
        self.assertEqual(cpp.rank(source), 42)

    def test_cpp_resource_loading_is_independent_of_current_directory(self) -> None:
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                # Force a fresh grammar load from the new directory.
                cpp_module._shared_grammar = None
                cpp = Cpp()
                first = cpp.unrank(0)
                self.assertTrue(first.startswith("#include <iostream>"))
                self.assertEqual(cpp.rank(first), 0)
            finally:
                os.chdir(original)

    def test_cpp_instances_share_one_compiled_grammar(self) -> None:
        self.assertIs(Cpp()._grammar, Cpp()._grammar)

    def test_cpp_repr(self) -> None:
        self.assertEqual(repr(Cpp()), "Cpp()")

    def test_cpp_facade_is_minimal(self) -> None:
        public = {name for name in dir(Cpp()) if not name.startswith("_")}
        self.assertEqual(public, {"rank", "unrank"})

    def test_cpp_rejects_nonmember(self) -> None:
        with self.assertRaisesRegex(CppError, "supported C\\+\\+ space"):
            Cpp().rank("int main() {}")

    def test_cpp_validates_public_inputs(self) -> None:
        class IntegerSubclass(int):
            pass

        cpp = Cpp()
        with self.assertRaises(TypeError):
            cpp.rank(b"not text")  # type: ignore[arg-type]
        for index in (True, IntegerSubclass(0)):
            with self.subTest(index=index), self.assertRaises(TypeError):
                cpp.unrank(index)
        with self.assertRaises(ValueError):
            cpp.unrank(-1)

    def test_cpp_shared_instance_is_thread_safe(self) -> None:
        cpp = Cpp()

        def round_trip(index: int) -> int:
            return cpp.rank(cpp.unrank(index))

        indices = list(range(80)) * 2
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(list(executor.map(round_trip, indices)), indices)

    def test_documented_construct_witnesses(self) -> None:
        cpp = Cpp()
        witnesses = (
            (38, "return f(a);"),
            (84, "return (int)data.size();"),
            (702, "std::cout << (1)"),
            (1_458, "std::cout << (msg)"),
            (2_730, "a = 1;"),
            (16_842, "a += 1;"),
            (60_186, "data.push_back(1);"),
            (549_950, "ratio = 0.1;"),
            (17_878_658, "for ("),
            (21_355_866, "while ("),
            (328_672_580, "if ("),
            (10_471_868_400_354, "    if (b < c)"),
            (12_226_027_254_774, "a < b && b < c"),
            (14_594_073_439_866, "} else {"),
            (159_584_824, "return (a < b ? 1 : 2);"),
        )
        for index, construct in witnesses:
            with self.subTest(index=index, construct=construct):
                source = cpp.unrank(index)
                self.assertIn(construct, source)
                self.assertEqual(cpp.rank(source), index)


class TestErrors(unittest.TestCase):
    def test_nonmembers(self) -> None:
        grammar = Grammar.from_text('value : "yes" | "no"')
        for value in ("", "y", "yes!", "maybe"):
            with self.subTest(value=value), self.assertRaises(NotInLanguage):
                grammar.rank(value)

    def test_rank_requires_a_string(self) -> None:
        grammar = Grammar.from_text('value : "x"')
        for value in (None, 1, b"x", True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                grammar.rank(value)  # type: ignore[arg-type]

    def test_unrank_requires_a_nonnegative_exact_integer(self) -> None:
        class IntegerSubclass(int):
            pass

        grammar = Grammar.from_text('value : "a" | "b"')
        for index in (0.0, "0", None, True, False, IntegerSubclass(0)):
            with self.subTest(index=index), self.assertRaises(TypeError):
                grammar.unrank(index)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            grammar.unrank(-1)

    def test_count_requires_a_nonnegative_exact_integer(self) -> None:
        class IntegerSubclass(int):
            pass

        grammar = Grammar.from_text('value : "x"')
        for weight in (1.0, "1", True, IntegerSubclass(1)):
            with self.subTest(weight=weight), self.assertRaises(TypeError):
                grammar.count_strings(weight)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            grammar.count_strings(-1)

    def test_invalid_iteration_bounds(self) -> None:
        grammar = Grammar.from_text(BINARY)
        for limit, start in [(-1, 0), (1, -1), (True, 0), (1, False)]:
            with self.subTest(limit=limit, start=start), self.assertRaises((TypeError, ValueError)):
                list(grammar.iter_strings(limit=limit, start=start))

    def test_invalid_max_weight(self) -> None:
        for value in (-1, 1.5, True):
            with self.subTest(value=value), self.assertRaises((TypeError, ValueError)):
                Grammar.from_text('value : "x"', max_weight=value)  # type: ignore[arg-type]

    def test_finite_language_overflow(self) -> None:
        grammar = Grammar.from_text('value : "a" | "b"', max_weight=4)
        self.assertEqual(grammar.unrank(0), "a")
        self.assertEqual(grammar.unrank(1), "b")
        with self.assertRaises(LimitExceeded):
            grammar.unrank(2)

    def test_max_weight_cap(self) -> None:
        grammar = Grammar.from_text('value : "x" | "x" value', max_weight=2)
        self.assertEqual(grammar.unrank(1), "xx")
        self.assertEqual(grammar.rank("xx"), 1)
        with self.assertRaises(LimitExceeded):
            grammar.unrank(2)
        with self.assertRaises(LimitExceeded):
            grammar.rank("xxx")

    def test_ill_founded_grammars_fail_at_construction(self) -> None:
        shapes = (
            'value : value "x" | "x"',
            'value : value | "x"',
            'value : "" value | "x"',
            'first : second | "x"\nsecond : first',
        )
        for text in shapes:
            with self.subTest(text=text), self.assertRaises(IllFoundedGrammar):
                Grammar.from_text(text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
