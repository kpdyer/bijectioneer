# Runnable examples

Install Bijectioneer from PyPI, then download and run any of the scripts
linked below. For example, save [`quickstart.py`](quickstart.py) and run
these commands in the same directory.

```bash
python -m pip install bijectioneer
python quickstart.py
```

All examples use only Bijectioneer and the standard library except
`fte_formats.py`, which also needs libfte. Install the extra with
`python -m pip install 'bijectioneer[fte]'`. Without libfte, the script prints
installation instructions and exits.

- [`quickstart.py`](quickstart.py) counts balanced strings and jumps to rank `10**12`.
- [`regex_language.py`](regex_language.py) converts ticket IDs to readable
  references and back, then explores finite and infinite regex languages.
- [`cfg_languages.py`](cfg_languages.py) ranks arithmetic expressions and C++ programs.
- [`cpp_language.py`](cpp_language.py) generates complete C++ programs and recovers their ranks.
- [`catalog.py`](catalog.py) ranks catalog values and limits a format with `FinitePrefix`.
- [`versioned_formats.py`](versioned_formats.py) pins a format with `get_format()`
  and restores its [ordering](../docs/versioning.md).
- [`custom_backend.py`](custom_backend.py) implements `rank()` and `unrank()` for perfect squares.
- [`fte_formats.py`](fte_formats.py) encrypts bytes into C++ source with libfte's
  default authenticated mode, then uses FF1 within and across formats.

The test suite runs every script. See the [examples guide](../docs/examples.md)
for annotated examples and more tasks.
