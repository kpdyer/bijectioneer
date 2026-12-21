# Format packages

Each format maps the strings it accepts to consecutive integers starting
at zero. Its guide gives the exact spelling and order, examples in both
directions, and commands to run its tests and benchmark.

| Format guide | Language | Accepted strings | Default benchmark count |
| --- | --- | --- | ---: |
| [`Cpp()`](cpp/) | Context-free | Complete programs in a fixed C++ subset | 100 |
| [`card_number_syntax`](card_number_syntax/) | Regular | 13 to 16 digits with a listed issuer prefix | 10,000 |
| [`email_address`](email_address/) | Regular | ASCII dot-atom addresses with a lowercase DNS domain | 1,000 |

The two regular formats are singletons. They use `bijectioneer.regex` to
order strings by length, then by each format's alphabet. The card format
accepts exactly 2,224,800,000,000,000 strings. Email addresses have no
length limit.

`Cpp()` instances share one compiled grammar per process. The
`bijectioneer.cfg` engine orders programs by structural weight, then by
production order. The search stops at weight 200,000.

All three formats require exact spelling. They don't check mail delivery,
card issuance, Luhn validity, or whether a program is safe to run.
Invalid strings and ranks beyond a format's range raise
`FormatError` for the regular formats or `CppError` for C++. Wrong types
raise `TypeError` and negative indices raise `ValueError`.

If you store or transmit ranks, pin the ordering with
[`get_format(name, version=...)`](../../../docs/versioning.md).
Published versions are immutable. Tests check sample ranks against fixed
values for each version.

Use `FinitePrefix` to take a fixed number of ranks from any format.
[`examples/catalog.py`](../../../examples/catalog.py) shows all three
formats and `FinitePrefix`. The [cookbook](../../../docs/examples.md)
walks through the examples. The [FTE guide](../../../docs/fte.md) covers
authenticated byte messages and deterministic FF1 with libfte.

## Tests and benchmarks

Each package has its own tests and benchmark. Its `definition.py` lists
published versions and benchmark defaults. From the repository root,
run all format tests without external dependencies.

```text
PYTHONPATH=src python3 -m unittest discover \
  -s src/bijectioneer/formats -t src -p 'test_functional.py' -v
```

Run a single benchmark by format name.

```text
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark
```

The defaults vary with the cost of each format. Set `--count`,
`--max-index-bits`, and `--chunk-size` to change the workload.
The [shared runner](../../../docs/format-benchmarks.md) in `_support.py`
generates deterministic indices across the requested range, warms up and
times `rank()` and `unrank()` separately, and checks every round trip.
It reports rates, average value length, and timing variation across chunks.
