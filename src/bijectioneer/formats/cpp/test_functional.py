from importlib import resources
import unittest

from bijectioneer import RankError
from bijectioneer.formats import _support
from bijectioneer.formats.cpp import Cpp, CppError
from bijectioneer.formats.cpp.definition import SPEC


MINIMAL_PROGRAM = """#include <iostream>
#include <string>
#include <vector>
int a = 0, b = 0, c = 0, i = 0, j = 0, n = 0, x = 0, p = 0, sum = 0, idx = 0, tmp = 0, acc = 0, count = 0, total = 0, value = 0, result = 0, counter = 0, balance = 0;
double ratio = 0.0, delta = 0.0, avg = 0.0;
std::string msg = "", name = "", line = "";
std::vector<int> data, items;
int f(int p) { return p * p; }
int clamp(int v) { return v < 0 ? 0 : v; }
int max2(int a, int b) { return a > b ? a : b; }
int main() {
  return 0;
}
"""


def _program(statements: str = "", return_expression: str = "0") -> str:
    marker = "  return 0;\n"
    return MINIMAL_PROGRAM.replace(
        marker, f"{statements}  return {return_expression};\n"
    )


class TestCpp(_support.FormatFunctionalTests):
    spec = SPEC
    cpp: Cpp

    @classmethod
    def setUpClass(cls) -> None:
        cls.cpp = Cpp()

    def test_readme_unrank_example(self) -> None:
        source = self.cpp.unrank(42)
        self.assertEqual(self.cpp.rank(source), 42)
        self.assertEqual(
            source.splitlines()[-3:],
            ["int main() {", "  return f(j);", "}"],
        )

    def test_readme_rank_example(self) -> None:
        source = _program(
            "  data.push_back(1);\n", return_expression="(int)data.size()"
        )
        self.assertEqual(self.cpp.rank(source), 369_016)
        self.assertEqual(self.cpp.unrank(369_016), source)

    def test_minimal_program_is_rank_zero(self) -> None:
        self.assertEqual(self.cpp.unrank(0), MINIMAL_PROGRAM)
        self.assertEqual(self.cpp.rank(MINIMAL_PROGRAM), 0)

    def test_representative_grammar_construct_witnesses(self) -> None:
        witnesses = (
            (702, "  std::cout << (1) << std::endl;"),
            (60_186, "  data.push_back(1);"),
            (549_950, "  ratio = 0.1;"),
            (17_878_658, "  for (i = 0; i < 2; i++) {"),
            (21_355_866, "  while (a < b) {"),
            (159_584_824, "  return (a < b ? 1 : 2);"),
            (328_672_580, "  if (a < b) {"),
            (14_594_073_439_866, "  } else {"),
        )
        for index, construct in witnesses:
            with self.subTest(index=index, construct=construct):
                source = self.cpp.unrank(index)
                self.assertIn(construct, source)
                self.assertEqual(self.cpp.rank(source), index)

    def test_handwritten_expression_and_nesting_members(self) -> None:
        cases = (
            (
                _program("  a = 1 + 2 * 3;\n", return_expression="a"),
                9_913_895_588_884,
            ),
            (
                _program('  msg += name + "hi there";\n'),
                18_393_058_713_952_588_027_540_164_220,
            ),
            (
                _program(
                    "  if (!(a < b) || data.empty()) {\n"
                    "    a = max2(1, 2);\n"
                    "  }\n",
                    return_expression="clamp(a)",
                ),
                16_022_577_214_374_772_128,
            ),
            (
                _program(
                    "  if (a < b) {\n"
                    "    while (a < b) {\n"
                    "      a++;\n"
                    "    }\n"
                    "  } else {\n"
                    "    data.clear();\n"
                    "  }\n"
                ),
                1_585_945_243_843_090,
            ),
        )
        for source, expected_rank in cases:
            with self.subTest(expected_rank=expected_rank):
                self.assertEqual(self.cpp.rank(source), expected_rank)
                self.assertEqual(self.cpp.unrank(expected_rank), source)

    def test_canonical_whitespace_and_spelling_are_required(self) -> None:
        near_misses = (
            MINIMAL_PROGRAM.replace("  return 0;", "    return 0;"),
            MINIMAL_PROGRAM.replace("  return 0;", "\treturn 0;"),
            MINIMAL_PROGRAM.replace("  return 0;", "  return  0;"),
            MINIMAL_PROGRAM.replace("int main() {\n", "int main(){\n"),
            MINIMAL_PROGRAM.replace("\n", "\r\n"),
            MINIMAL_PROGRAM.removesuffix("\n"),
            MINIMAL_PROGRAM.replace("int main() {\n", "int main() {\n\n"),
        )
        for source in near_misses:
            with self.subTest(source_tail=source[-40:]):
                with self.assertRaisesRegex(
                    CppError,
                    "program is not in Bijectioneer's supported C\\+\\+ space",
                ):
                    self.cpp.rank(source)

    def test_valid_cpp_outside_the_closed_subset_is_rejected(self) -> None:
        near_misses = (
            _program("  int local = 0;\n"),
            _program(return_expression="-1"),
            _program(return_expression="a / b"),
            _program('  msg = "Hello";\n'),
            _program("  if (a < b) {}\n"),
            _program("  data[0] = 1;\n"),
            MINIMAL_PROGRAM.replace(
                "#include <vector>\n", "#include <vector>\n#include <array>\n"
            ),
        )
        for source in near_misses:
            with self.subTest(source_tail=source[-80:]):
                with self.assertRaises(CppError):
                    self.cpp.rank(source)

    def test_input_validation_and_error_hierarchy(self) -> None:
        self.assertTrue(issubclass(CppError, RankError))
        self.assertEqual(repr(self.cpp), "Cpp()")

        for value in (None, b"", 0):
            with self.subTest(rank_value=value):
                with self.assertRaisesRegex(TypeError, "value must be a string"):
                    self.cpp.rank(value)  # type: ignore[arg-type]

        for index in (True, 1.0, "0"):
            with self.subTest(unrank_index=index):
                with self.assertRaisesRegex(
                    TypeError, "index must be a non-negative integer"
                ):
                    self.cpp.unrank(index)  # type: ignore[arg-type]

        with self.assertRaisesRegex(
            ValueError, "index must be a non-negative integer"
        ):
            self.cpp.unrank(-1)

    def test_packaged_grammar_resource_loads(self) -> None:
        grammar = (
            resources.files("bijectioneer.formats.cpp")
            .joinpath("grammar.g")
            .read_text(encoding="utf-8")
        )
        self.assertIn("%weight tokens", grammar)
        self.assertIn('program : "#include <iostream>', grammar)
        self.assertIn('vvar : "data" | "items"', grammar)
        self.assertEqual(self.cpp.unrank(0), MINIMAL_PROGRAM)

    def test_benchmark_configuration_is_practical_for_cpp(self) -> None:
        self.assertEqual(SPEC.display_name, "Cpp()")
        self.assertEqual(SPEC.benchmark_count, 100)


if __name__ == "__main__":
    unittest.main()
