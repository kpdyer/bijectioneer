"""Public catalog API tests."""

from __future__ import annotations

import importlib
import io
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import bijectioneer.formats as languages
from bijectioneer import Bijection, Regex
from bijectioneer.formats import _support
from bijectioneer.formats._regex import RegexFormat


_FORMAT_PACKAGES = {"cpp", "card_number_syntax", "email_address"}


class TestLanguagesAPI(unittest.TestCase):
    def test_catalog_exports_are_explicit_and_importable(self) -> None:
        expected = {
            "Cpp",
            "CppError",
            "FinitePrefix",
            "FinitePrefixError",
            "FormatError",
            "VersionedFormat",
            "card_number_syntax",
            "email_address",
            "format_names",
            "format_versions",
            "get_format",
            "latest_version",
        }
        self.assertEqual(set(languages.__all__), expected)
        for name in expected:
            self.assertTrue(hasattr(languages, name), name)

    def test_every_singleton_is_a_bijection(self) -> None:
        singletons = (languages.card_number_syntax, languages.email_address)
        for language in singletons:
            with self.subTest(language=repr(language)):
                self.assertIsInstance(language, Bijection)
                self.assertIsInstance(language._regex, Regex)
                value = language.unrank(0)
                self.assertEqual(language.rank(value), 0)

    def test_regex_presets_compile_once_on_first_use(self) -> None:
        with patch("bijectioneer.formats._regex.Regex", wraps=Regex) as compile_regex:
            preset = RegexFormat("digits", "[0-9]", "0123456789")
            compile_regex.assert_not_called()
            with ThreadPoolExecutor(max_workers=4) as pool:
                values = list(pool.map(preset.unrank, range(10)))
            self.assertEqual(values, list("0123456789"))
            self.assertEqual(preset.cardinality, 10)
            self.assertEqual(preset.rank("7"), 7)
            compile_regex.assert_called_once()

    def test_format_errors_omit_rejected_values(self) -> None:
        for language, value in (
            (languages.card_number_syntax, "4111 1111 1111 1111"),
            (languages.email_address, "person@Example.com"),
        ):
            with self.subTest(language=language):
                with self.assertRaises(languages.FormatError) as caught:
                    language.rank(value)
                self.assertNotIn(value, str(caught.exception))
                self.assertIn(repr(language), str(caught.exception))

    def test_every_catalog_format_belongs_to_a_supported_class(self) -> None:
        formats_by_class = {
            "Regular": ("card_number_syntax", "email_address"),
            "Context-free": ("Cpp",),
        }
        exported: set[str] = set()
        for class_name, names in formats_by_class.items():
            with self.subTest(class_name=class_name):
                self.assertTrue(all(name in languages.__all__ for name in names))
                exported.update(names)
        self.assertEqual(len(exported), len(_FORMAT_PACKAGES))

    def test_every_format_owns_documentation_tests_and_a_benchmark(self) -> None:
        root = Path(__file__).parents[1] / "src" / "bijectioneer" / "formats"
        discovered = {
            path.name
            for path in root.iterdir()
            if path.is_dir()
            and not path.name.startswith("_")
            and (path / "__init__.py").is_file()
        }
        self.assertEqual(discovered, _FORMAT_PACKAGES)

        required = {
            "README.md",
            "__init__.py",
            "benchmark.py",
            "definition.py",
            "test_functional.py",
        }
        for name in sorted(_FORMAT_PACKAGES):
            with self.subTest(format=name):
                directory = root / name
                contents = {path.name for path in directory.iterdir()}
                self.assertTrue(required.issubset(contents))

                definition = importlib.import_module(
                    f"bijectioneer.formats.{name}.definition"
                )
                self.assertEqual(definition.SPEC.directory, name)
                self.assertGreater(definition.SPEC.benchmark_count, 0)
                importlib.import_module(f"bijectioneer.formats.{name}.benchmark")

    def test_shared_benchmark_measures_rank_and_unrank(self) -> None:
        spec = _support.FormatSpec(
            "test_decimal",
            "Regex('[0-9]{4}')",
            lambda: Regex("[0-9]{4}"),
            benchmark_count=4,
        )
        output = io.StringIO()
        with redirect_stdout(output):
            _support.benchmark(
                spec,
                ["--count", "4", "--max-index-bits", "8", "--chunk-size", "2"],
            )

        report = output.getvalue()
        self.assertIn("# Regex('[0-9]{4}') rank/unrank benchmark", report)
        self.assertIn("| Format | Values | Rank | Unrank |", report)
        self.assertIn("4 values", report)
        self.assertIn("indices up to 8 bits", report)
        self.assertIn("chunks of 2", report)

    def test_benchmark_indices_are_deterministic_and_span_the_bit_ceiling(self) -> None:
        indices = _support._indices(9, 32)
        self.assertEqual(indices, _support._indices(9, 32))
        self.assertEqual(indices[0], 0)
        self.assertEqual(indices[-1].bit_length(), 32)
        self.assertEqual(
            [index.bit_length() for index in indices],
            [0, 4, 8, 12, 16, 20, 24, 28, 32],
        )
        self.assertTrue(all(index >= 0 for index in indices))

    def test_benchmark_indices_respect_a_finite_format_boundary(self) -> None:
        self.assertEqual(
            _support._indices(7, 64, max_index=6),
            [0, 1, 2, 3, 4, 5, 6],
        )

    def test_shared_benchmark_rejects_a_broken_bijection(self) -> None:
        class BrokenLanguage:
            def unrank(self, index: int) -> str:
                return str(index)

            def rank(self, value: str) -> int:
                return 0

        spec = _support.FormatSpec("broken", "BrokenLanguage", BrokenLanguage)
        with self.assertRaisesRegex(RuntimeError, "failed benchmark warmup"):
            _support.benchmark(
                spec,
                ["--count", "2", "--max-index-bits", "8"],
            )


if __name__ == "__main__":
    unittest.main()
