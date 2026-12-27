# Bijectioneer

[![PyPI version](https://badgen.net/pypi/v/bijectioneer)](https://pypi.org/project/bijectioneer/)
[![Tests](https://github.com/kpdyer/bijectioneer/actions/workflows/test.yml/badge.svg)](https://github.com/kpdyer/bijectioneer/actions/workflows/test.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Bijectioneer is a Python library that gives you random access to sets of
strings too large to list. Define a format with a regular expression or an
unambiguous context-free grammar. `rank()` finds a string's position, or
*rank*. `unrank()` returns the string at that position without generating
earlier matches.

Use ranks to replay a failing parser test by number or split a search
across workers.
[libfte](https://github.com/kpdyer/libfte) can use the same mapping to
turn encrypted data into text that matches your format.

## Install

Install Bijectioneer from PyPI with Python 3.10 or newer. The core library
has no runtime dependencies.

```bash
python -m pip install bijectioneer
```

## From one integer to a C++ program

This 100-bit integer identifies a complete C++ source file in the built-in
grammar. If your parser fails on it, save the rank and format version to
recreate the file byte for byte.

```python
from bijectioneer.formats import get_format

cpp = get_format("cpp", version=1)
index = 653_213_665_429_203_112_177_191_271_930

source = cpp.unrank(index)
print(source, end="")
assert cpp.rank(source) == index
```

The program's `main` function prints the first eight Fibonacci numbers,
one per line. The
[fixed preamble](https://github.com/kpdyer/bijectioneer/blob/main/src/bijectioneer/formats/cpp/README.md#example-outputs)
includes the headers and declares the variables.

```cpp
int main() {
  a = 0;
  b = 1;
  for (i = 0; i < 8; i++) {
    std::cout << (a) << std::endl;
    tmp = a + b;
    a = b;
    b = tmp;
  }
  return 0;
}
```

## Turn ticket IDs into readable references

Your support system assigns numeric ticket IDs. Give customers a short
reference they can read over the phone, like `AJ-0042`. Each reference has
two letters, a dash, and four digits. Skip `I` and `O` to avoid confusion
with `1` and `0`.

The email service uses `unrank()` to turn a ticket ID into a reference.
When a customer calls, the support app uses `rank()` to recover the ID.
Neither service needs to store a table of ID and reference pairs.

```python
from bijectioneer import Regex

references = Regex(r"[A-HJ-NP-Z]{2}-[0-9]{4}")
assert references.cardinality == 5_760_000

# Ticket IDs start at 1. Ranks start at 0.
ticket_id = 80_043
reference = references.unrank(ticket_id - 1)
assert reference == "AJ-0042"
assert references.rank("AJ-0042") + 1 == ticket_id
```

The eight prefixes from `AA` through `AH` cover the first 80,000 tickets.
The pattern skips `I`, so the next reference is `AJ-0000`. That puts
`AJ-0042` at rank 80,042, which corresponds to ticket 80,043.

Keep the same pattern, alphabet, and Bijectioneer version in both services
so old references still work. References are predictable, so check access
separately before showing a ticket.

## Define a language

[`Regex`](https://github.com/kpdyer/bijectioneer/blob/main/docs/regex.md)
matches whole strings and counts each once, even when alternatives overlap.
It sorts by length, then by alphabet order (ASCII by default, including
control characters). `cardinality` is the exact number of strings, or
`None` for an infinite language.

[`UnambiguousCfg`](https://github.com/kpdyer/bijectioneer/blob/main/docs/cfg.md)
handles recursive syntax. You can jump to rank one trillion in a language
of balanced parentheses without generating earlier strings.

```python
from bijectioneer import UnambiguousCfg

pairs = UnambiguousCfg('s : "" | "(" s ")" s')
assert pairs.unrank(42) == "(()())()()"

value = pairs.unrank(10**12)
assert len(value) == 48
assert pairs.rank(value) == 10**12
```

Each string must have exactly one derivation. Recursive paths must consume
positive weight before revisiting a rule. Strings sort by total weight,
then production order and how the production distributes that weight.
By default, weight is character count. Here, only `x`, `(x+x)`, and
`(x*x)` fit in five characters.

```python
from bijectioneer import UnambiguousCfg

expressions = UnambiguousCfg("""
    expr : "x" | "(" expr op expr ")"
    op : "+" | "*"
""")
assert expressions.count_up_to(max_weight=5) == 3
assert expressions.unrank(1) == "(x+x)"
assert expressions.rank("(x*x)") == 2
```

The [`Bijection` protocol](https://github.com/kpdyer/bijectioneer/blob/main/docs/backends.md)
requires only `rank()` and `unrank()`. Catch `bijectioneer.RankError` for
nonmembers or ranks beyond the end of a language.

## Use a catalog format

| Format | What it contains | Limit |
| --- | --- | --- |
| [`email_address`](https://github.com/kpdyer/bijectioneer/tree/main/src/bijectioneer/formats/email_address) | ASCII dot-atom addresses with lowercase domains | Unbounded |
| [`card_number_syntax`](https://github.com/kpdyer/bijectioneer/tree/main/src/bijectioneer/formats/card_number_syntax) | 13 to 16 digits with selected issuer prefixes, without Luhn validation | 2,224,800,000,000,000 values |
| [`Cpp()`](https://github.com/kpdyer/bijectioneer/tree/main/src/bijectioneer/formats/cpp) | Complete source files in a fixed C++ subset | 200,000 units of grammar weight |

Save the format name and version with each rank you want to reproduce.
Each published version fixes membership, spelling, and rank order across
releases. Omitting `version` selects the latest ordering. For custom
languages, save the package version and constructor arguments. See
[format versioning](https://github.com/kpdyer/bijectioneer/blob/main/docs/versioning.md)
and the [stability contract](https://github.com/kpdyer/bijectioneer/blob/main/docs/stability.md).

Preserve case, spaces, and line endings. Treat generated text as untrusted.
A match doesn't prove a mailbox exists, a card is valid, or a program is
safe to run. Ranks are deterministic and provide no secrecy or randomness.

## Use with libfte

Install the optional `fte` extra for libfte 0.4.x.

```bash
python -m pip install 'bijectioneer[fte]'
```

[libfte](https://github.com/kpdyer/libfte) encrypts the message and
Bijectioneer maps the result to a complete program in its C++ subset.
The source text is the ciphertext.

```python
import os

import fte
from bijectioneer.formats import FinitePrefix, get_format

programs = FinitePrefix(get_format("cpp", version=1), cardinality=2**512)
cipher = fte.FTE(output_format=programs, key=os.urandom(32))

source = cipher.encrypt(b"hello world")
print(source, end="")
assert cipher.decrypt(source) == b"hello world"
```

`FinitePrefix` selects the first `2**512` programs, enough for up to 35
bytes of plaintext with libfte 0.4. Preserve the text exactly, including
whitespace, and don't run it. The [libfte guide](https://github.com/kpdyer/bijectioneer/blob/main/docs/fte.md)
also shows how to map between finite formats with FF1.

fteproxy needs fixed-width byte records and can't use Bijectioneer directly.
The [integration notes](https://github.com/kpdyer/bijectioneer/blob/main/docs/fteproxy.md)
show a tested example and explain what still needs to change in fteproxy.

## Development

- [Runnable examples](https://github.com/kpdyer/bijectioneer/blob/main/examples/README.md)
  and [cookbook](https://github.com/kpdyer/bijectioneer/blob/main/docs/examples.md)
- [Tests and contributing](https://github.com/kpdyer/bijectioneer/blob/main/CONTRIBUTING.md)
  and [benchmarks](https://github.com/kpdyer/bijectioneer/blob/main/docs/format-benchmarks.md)
- [Private security reports](https://github.com/kpdyer/bijectioneer/blob/main/SECURITY.md)
  and [MIT license](https://github.com/kpdyer/bijectioneer/blob/main/LICENSE)
