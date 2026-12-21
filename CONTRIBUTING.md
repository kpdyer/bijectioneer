# Contributing

## Development setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -e .
python3 -m pip install --group dev
python3 -m ruff check .
python3 -m mypy src/bijectioneer
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Use pip 25.1 or newer for `--group dev`. The suite runs each format's
tests, the examples, and libfte compatibility checks. Install the optional
extra to run authenticated and FF1 examples and integration tests.

```bash
python3 -m pip install -e '.[fte]'
python3 -m unittest discover -s tests -v
python3 examples/fte_formats.py
```

The core has no runtime dependencies. The development group includes the
tools to build and check releases.

```bash
python3 -m build
python3 -m twine check --strict dist/*
```

## Language changes are data migrations

Changes to membership, spelling, or rank order can change how stored
ranks decode, even with the same Python API. For custom languages, document
the impact and keep known examples. For catalog formats, publish a new
format version and keep every previous ordering available. Follow the
[versioning guide](docs/versioning.md) to freeze test vectors and check
compatibility with the previous release.

For each new language, document the value type, ordering, cardinality or
search limit, ambiguity assumptions, complexity, and safety limits. Give
at least three practical examples.

Keep each catalog format in its own package under
[`src/bijectioneer/formats/`](src/bijectioneer/formats/). Include
`definition.py` with `VERSIONS`, a README, `test_functional.py`, and
`benchmark.py`. Keep pinned factory arguments and performance notes there.

## Tests and documentation

- Test every value in small finite languages when practical. For large or
  infinite languages, check round trips at widely spaced, very large ranks.
- Test invalid types, nonmembers, resource limits, and shared instances.
- Make each Python block in the guides runnable on its own. Add or update
  a complete program in `examples/`. The suite runs both.
- For a new catalog format, include a value and its rank in the
  [cookbook](docs/examples.md) and link the guide from the catalog tables.

Open an issue before a major architecture or ordering change to discuss
how it affects stability.
