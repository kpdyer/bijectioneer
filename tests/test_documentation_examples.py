"""Run each Python example on its own and check local links."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import re
import tempfile
import unittest
from urllib.parse import unquote


_MARKDOWN_LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
_FENCED_BLOCK = re.compile(r"^```.*?^```[ \t]*$", re.MULTILINE | re.DOTALL)


def _user_facing_guides(root: Path) -> Iterator[Path]:
    yield from sorted(root.glob("*.md"))
    for directory in ("docs", "examples", "src"):
        yield from sorted((root / directory).rglob("*.md"))


def _python_blocks(path: Path) -> Iterator[tuple[int, str]]:
    lines = enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
    for number, line in lines:
        if line.strip() != "```python":
            continue
        source = []
        for _, line in lines:
            if line.strip() == "```":
                yield number + 1, "\n".join(source) + "\n"
                break
            source.append(line)
        else:
            raise AssertionError(f"unterminated Python block in {path}")


class TestDocumentationExamples(unittest.TestCase):
    def test_all_user_facing_python_blocks_run_independently(self) -> None:
        root = Path(__file__).parents[1]
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)

        for path in _user_facing_guides(root):
            for line_number, source in _python_blocks(path):
                label = f"{path.relative_to(root)}:{line_number}"
                with self.subTest(example=label), redirect_stdout(io.StringIO()):
                    try:
                        code = compile(source, label, "exec")
                        exec(code, {"__name__": "__documentation_example__"})
                    except ModuleNotFoundError as error:
                        if error.name == "fte" and "import fte" in source.splitlines():
                            self.skipTest("requires the optional 'fte' extra")
                        raise

    def test_all_local_documentation_links_resolve(self) -> None:
        root = Path(__file__).parents[1]
        repository_url = "https://github.com/kpdyer/bijectioneer/"
        for path in _user_facing_guides(root):
            prose = _FENCED_BLOCK.sub("", path.read_text(encoding="utf-8"))
            for target in _MARKDOWN_LINK.findall(prose):
                if target.startswith(repository_url + "blob/main/"):
                    target = target.removeprefix(repository_url + "blob/main/")
                    base = root
                elif target.startswith(repository_url + "tree/main/"):
                    target = target.removeprefix(repository_url + "tree/main/")
                    base = root
                elif "://" in target or target.startswith(("#", "mailto:")):
                    continue
                else:
                    base = path.parent
                relative = unquote(target.split("#", 1)[0])
                with self.subTest(source=path.relative_to(root), target=target):
                    self.assertTrue((base / relative).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
