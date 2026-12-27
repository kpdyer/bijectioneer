# Examples cookbook

Every language supports `rank(value)` and `unrank(index)`. Ranks start at
zero. The test suite runs each snippet independently and checks the full
programs in [`examples/`](../examples/).

## Use catalog formats

```python
from bijectioneer.formats import card_number_syntax, email_address

assert email_address.unrank(42) == "a@a.bq"
assert email_address.rank("a@a.bq") == 42
assert card_number_syntax.rank("4111111111111111") == 734911111111111
```

The [format catalog](../src/bijectioneer/formats/README.md) defines which
strings match. A match doesn't guarantee mail delivery, an active card
account, or a program that's safe to run.

## Enumerate a language

Pass consecutive ranks to `unrank()` to list strings in order.

```python
from bijectioneer.formats import email_address

first_five = [email_address.unrank(i) for i in range(5)]
assert first_five == ["a@a.aa", "a@a.ab", "a@a.ac", "a@a.ad", "a@a.ae"]
```

An infinite language accepts every nonnegative index its backend supports.
A finite regex or preset has a last rank of `cardinality - 1` and rejects
larger indices.

```python
from bijectioneer.formats import card_number_syntax as cards

assert cards.cardinality == 2224800000000000
last = cards.cardinality - 1
assert cards.unrank(last) == "6599999999999999"
assert cards.rank("6599999999999999") == last
```

## Rank an existing value

```python
from bijectioneer.formats import email_address

index = email_address.rank("alice@example.com")
assert index == 81749691019611555221059232
assert email_address.unrank(index) == "alice@example.com"
```

`Alice@example.com` has a different rank. `Alice@Example.com` has no rank
because the domain must be lowercase.

## Handle a nonmember

Catch `RankError` for domain errors. Wrong Python types raise `TypeError`,
and negative indices raise `ValueError`.

```python
from bijectioneer import RankError
from bijectioneer.formats import email_address

try:
    email_address.rank("not an address")
except RankError:
    print("Invalid address")
```

## Limit a format to a finite prefix

`FinitePrefix` keeps the first `cardinality` ranks in order. Its fingerprint
identifies the ordering and size. This prefix holds a million addresses.

```python
from bijectioneer.formats import FinitePrefix, get_format

emails = get_format("email_address", version=1)
prefix = FinitePrefix(emails, cardinality=10**6)
assert prefix.unrank(42) == "a@a.bq"
assert prefix.rank("a@a.bq") == 42
assert isinstance(prefix.fingerprint, bytes)
```

A [pinned format](versioning.md) supplies its public identity. For a custom
bijection without one, pass `identity=...` as bytes. Change it when the
ordering or its meaning changes. See the [FTE guide](fte.md) and
[`fte_formats.py`](../examples/fte_formats.py) for authenticated and
deterministic encryption with libfte.

## Define a language with a regular expression

`Regex` matches whole strings and sorts by length, then by alphabet order.
With `alphabet="10"`, `"1"` comes first.

```python
from bijectioneer import Regex

labels = Regex(r"[A-Z]{2}-[0-9]{4}")
assert labels.rank("CA-0042") == 520042
assert labels.unrank(520042) == "CA-0042"

binary = Regex("[01]+", alphabet="10")
assert [binary.unrank(i) for i in range(3)] == ["1", "0", "11"]
```

See the [regex guide](regex.md) for syntax, finite languages, and compiler limits.

## Define a language with a grammar

`UnambiguousCfg` sorts by total weight, then by production order.

```python
from bijectioneer import UnambiguousCfg

expressions = UnambiguousCfg("""
    expr : term | term "+" expr
    term : "x" | "y" | "(" expr ")"
""")
assert [expressions.unrank(i) for i in range(4)] == ["x", "y", "(x)", "(y)"]
index = expressions.rank("(x+y)+x")
assert expressions.unrank(index) == "(x+y)+x"
```

The [CFG guide](cfg.md) explains why the grammar must be unambiguous and
how weights limit the search.

## Divide a parser test across workers

The grammar below generates 23 balanced strings of up to eight parentheses,
including the empty string. Split them among three workers by giving each
worker every third rank. Worker 1 gets ranks 1, 4, 7, and so on.

```python
from bijectioneer import UnambiguousCfg

pairs = UnambiguousCfg('s : "" | "(" s ")" s')
count = pairs.count_up_to(max_weight=8)
assert count == 23

for index in range(1, count, 3):
    value = pairs.unrank(index)
    assert pairs.rank(value) == index
```

Save a failing rank with the grammar, weight limit, and Bijectioneer
version. Call `pairs.unrank(index)` to reproduce just that input.

## Generate C++ programs

`Cpp` returns complete source files in the [bundled C++ subset](../src/bijectioneer/formats/cpp/README.md).
Bijectioneer doesn't invoke a compiler.

```python
from bijectioneer.formats import Cpp

cpp = Cpp()
source = cpp.unrank(42)
assert source.startswith("#include <iostream>\n")
assert "int main()" in source
assert cpp.rank(source) == 42
```

## Reproduce stored ranks

Changing the language can change what a stored rank decodes to. Pin a
catalog version with `get_format()`. For custom languages, save the
Bijectioneer version and the regex pattern and alphabet, or the grammar
text and `max_weight`. Record what the language means to your application.

## Rank values other than strings

The [backend guide](backends.md) shows how to rank nonnegative perfect
squares, validate inputs, and handle domain errors. Run the example in
[`examples/custom_backend.py`](../examples/custom_backend.py).
