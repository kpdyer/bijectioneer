# Format rank/unrank benchmarks

Each catalog format has a benchmark alongside its implementation, README,
and functional tests. The benchmark calls `unrank(index)` to construct a
canonical value, then `rank(value)` to recover the non-negative index.

## Run a benchmark

Run the email benchmark with its defaults from the repository root.

```bash
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark
```

For a quick check, try two email addresses or ten C++ programs.

```bash
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark \
  --count 2 --max-index-bits 16 --chunk-size 1

PYTHONPATH=src python3 -m bijectioneer.formats.cpp.benchmark \
  --count 10 --max-index-bits 16 --chunk-size 2
```

For a larger run, sample 10,000 ranks up to 512 bits long.

```bash
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark \
  --count 10000 --max-index-bits 512 --chunk-size 1000
```

## Representative profiles

Each format sets its defaults in `definition.py`. The grammar and unbounded
regex use smaller samples to keep routine runs short.

| Format guide | Class | Measured language | Default count |
| --- | --- | --- | ---: |
| [`cpp`](../src/bijectioneer/formats/cpp/) | Context-free | `Cpp()` | 100 |
| [`card_number_syntax`](../src/bijectioneer/formats/card_number_syntax/) | Regular | `card_number_syntax` | 10,000 |
| [`email_address`](../src/bijectioneer/formats/email_address/) | Regular | `email_address` | 1,000 |

To compare formats, use the same arguments, Python build, and hardware.
For published results, increase `--count` and report the exact command.

## What one run does

The [shared runner](../src/bijectioneer/formats/_support.py) samples
`--count` reproducible indices starting at zero.

- For unbounded formats, the runner samples bit lengths up to
  `--max-index-bits`. It uses SHAKE-256 and sets the high bit to get each
  requested length.
- For formats with a declared finite size, the runner spaces indices evenly
  up to the last valid rank or the largest integer that fits the bit limit,
  whichever is smaller. It rejects counts larger than the domain.

The runner checks up to 100 round trips to warm up. It then times
`unrank()` on every index, runs garbage collection, and times `rank()` on
every generated value. The run fails at the first mismatched index.

By default, the runner splits each phase into about ten chunks of at most
1,000 values each. Choose a `--chunk-size` that gives several chunks long
enough for the system timer to measure reliably.

## Reading the result

The report lists the Python version, operating system, architecture, value
count, largest sampled bit length, and chunk size. Throughput depends on
the machine, interpreter, workload, and format settings.

- `Rank` and `Unrank` show operations per second. A fixed-length regex can
  be fast in both directions. A grammar can make a value cheap to generate
  but expensive to parse and rank.
- `Avg. size` is the mean of `len(value)`. Check whether a slower run also
  processed longer values.
- `Rank CV` and `Unrank CV` show the coefficient of variation in time per
  operation across chunks. If the times vary widely, repeat the run when
  the machine is less busy.

To check correctness alone, run the format's functional tests.

```bash
PYTHONPATH=src python3 -m unittest discover \
  -s src/bijectioneer/formats/email_address -p 'test_functional.py' -v
```

See the [format package index](../src/bijectioneer/formats/README.md) for
all formats and commands, and the [examples cookbook](examples.md) for
`rank()` and `unrank()` examples.
