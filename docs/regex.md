# Regular-expression languages

`Regex` counts, ranks and reconstructs whole strings that match a pattern.
Outer `^` and `$` anchors are optional. The implementation uses pure Python
with no runtime dependencies.

```python
from bijectioneer import Regex

language = Regex("[ab]{1,3}")
assert language.cardinality == 14
assert language.unrank(4) == "ba"
assert language.rank("ba") == 4
```

Run [`examples/regex_language.py`](../examples/regex_language.py) to see
finite enumeration, custom alphabet order, and nonmember errors.

## Ordering

`Regex` orders strings by length, then lexicographically (shortlex order).
The empty string has rank zero if the pattern accepts it.

The alphabet determines which characters can appear and their order.

```python
from bijectioneer import Regex

binary = Regex("[01]+", alphabet="10")
assert [binary.unrank(i) for i in range(3)] == ["1", "0", "11"]
```

Supply a finite, ordered iterable of unique one-character strings.
The default alphabet contains all 128 ASCII characters in code-point order,
including NUL and newline. Use a narrower alphabet to exclude controls from
`.` or negated classes.

Literals, even escaped ones, must belong to the alphabet. Ranges include
only characters in the alphabet, so `[a-z]` with `alphabet="cba"` accepts
`c`, `b`, and `a` in that order. The classes `\d`, `\w`, and `\s` use ASCII
definitions even with a Unicode alphabet.

If you store ranks, save the pattern and alphabet and pin the Bijectioneer
version. A parser fix can change which strings match and shift their ranks.

## Supported syntax

- Literals and escaped metacharacters
- Concatenation and `|` alternatives
- Capturing groups and `(?:...)` non-capturing groups
- `.`, character classes, ranges, and negated classes
- `?`, `*`, `+`, `{m}`, `{m,n}`, and `{m,}` repetitions with decimal bounds
- Lazy suffixes such as `*?`, which leave membership and order unchanged
- `\d`, `\w`, `\s` and their uppercase complements
- Common character, hexadecimal, and Unicode escapes

## Cardinality

`cardinality` gives the exact number of distinct strings, or `None` for an
infinite language. The compiler counts paths through a deterministic
automaton, so overlapping alternatives count each string once.

```python
from bijectioneer import Regex

assert Regex("a|a|[ab]").cardinality == 2
assert Regex("[^ab]", alphabet="ab").cardinality == 0
assert Regex("").cardinality == 1  # Only the empty string
assert Regex("[a-z]+").cardinality is None
assert Regex("[01]{256}").cardinality == 2**256
```

Use `range` to enumerate a small finite language.

```python
from bijectioneer import Regex

finite = Regex("[ab]{1,2}", alphabet="ab")
assert finite.cardinality is not None
values = [finite.unrank(i) for i in range(finite.cardinality)]
assert values == ["a", "b", "aa", "ab", "ba", "bb"]
```

`FinitePrefix` raises `ValueError` at construction if the requested prefix
exceeds the language's finite cardinality.

## Regex-backed catalog languages

The [format catalog](../src/bijectioneer/formats/README.md) includes
`email_address`, which checks address syntax and alphabet. Membership
doesn't guarantee delivery.

```python
from bijectioneer.formats import email_address

address = email_address.unrank(10000)
assert email_address.rank(address) == 10000
```

## Unsupported syntax and errors

`Regex` rejects backreferences, lookaround, recursion, conditionals, and
engine-specific code. It doesn't support substring search, capture
extraction, or substitution.

Invalid patterns raise `RegexSyntaxError`. Exceeding a compiler limit raises
its subclass `RegexComplexityError`. Nonmembers and indices past the last
rank raise `RegexError`.

```python
from bijectioneer import Regex
from bijectioneer.regex import RegexError

try:
    Regex("yes|no").rank("maybe")
except RegexError as error:
    print(error)
```

Indices must have type `int`. Other types raise `TypeError` and negative
indices raise `ValueError`.

## Compiler limits

| Resource | Maximum |
| --- | ---: |
| Pattern characters | 4,096 |
| Nested groups | 64 |
| Alphabet characters | 1,024 |
| Explicit repeat bound | 10,000 |
| NFA states | 8,192 |
| DFA states | 4,096 |
| DFA transition cells | 262,144 |
| Determinization work units | 5,000,000 |

For each alphabet character, the compiler charges one work unit per NFA
state examined and one per outgoing transition examined there. The limits
are independent of machine speed. Equivalent patterns can cost different
amounts to compile.
