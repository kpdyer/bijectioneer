"""Run the example scripts outside the checkout."""

from __future__ import annotations

from contextlib import redirect_stdout
import importlib.util
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest


class TestRunnableExamples(unittest.TestCase):
    def test_every_example_runs(self) -> None:
        root = Path(__file__).parents[1]
        examples = root / "examples"
        expected = {
            "catalog.py",
            "cfg_languages.py",
            "cpp_language.py",
            "custom_backend.py",
            "fte_formats.py",
            "quickstart.py",
            "regex_language.py",
            "versioned_formats.py",
        }
        self.assertEqual({path.name for path in examples.glob("*.py")}, expected)

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)

        for name in sorted(expected):
            with self.subTest(example=name), redirect_stdout(io.StringIO()) as output:
                runpy.run_path(str(examples / name), run_name="__main__")
                text = output.getvalue()
                self.assertTrue(text.strip())
                if name != "fte_formats.py":
                    continue
                if importlib.util.find_spec("fte") is None:
                    self.assertIn("Install the optional 'fte' extra", text)
                else:
                    for mode in ("authenticated", "equal formats", "cross format"):
                        self.assertIn(mode + ":", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
