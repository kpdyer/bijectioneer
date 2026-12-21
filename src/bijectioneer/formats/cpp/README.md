# Canonical C++ programs with `Cpp()`

`bijectioneer.formats.cpp.Cpp` maps complete C++ source files to
non-negative integers. Use it to generate reproducible test data or
fuzz a parser or compiler. A file must match [`grammar.g`](grammar.g)
byte for byte, including spaces and the final newline. The grammar
covers a small subset of C++, so `Cpp()` rejects many valid programs.

## Rank and unrank

`unrank()` returns the source at a given rank. `rank()` recovers that
integer from the source. Ranks start at zero.

```python
from bijectioneer.formats import Cpp

cpp = Cpp()
source = cpp.unrank(42)
assert cpp.rank(source) == 42
assert source.splitlines()[-3:] == ["int main() {", "  return f(j);", "}"]
```

If you store ranks, use `get_format("cpp", version=1)`. Save the name
and version or the returned format's `identity` bytes. Each
[published version](../../../../docs/versioning.md) keeps its ordering
across releases.

## Example outputs

Only the body of `main` varies. At rank 0 it contains just `return 0;`.
At rank 42 it returns `f(j)`. Rank 369,016 adds a vector operation.
This example shows the complete file, including the fixed preamble.

```python
from bijectioneer.formats import Cpp

source = """#include <iostream>
#include <string>
#include <vector>
int a = 0, b = 0, c = 0, i = 0, j = 0, n = 0, x = 0, p = 0, sum = 0, idx = 0, tmp = 0, acc = 0, count = 0, total = 0, value = 0, result = 0, counter = 0, balance = 0;
double ratio = 0.0, delta = 0.0, avg = 0.0;
std::string msg = "", name = "", line = "";
std::vector<int> data, items;
int f(int p) { return p * p; }
int clamp(int v) { return v < 0 ? 0 : v; }
int max2(int a, int b) { return a > b ? a : b; }
int main() {
  data.push_back(1);
  return (int)data.size();
}
"""

cpp = Cpp()
assert cpp.rank(source) == 369016
assert cpp.unrank(369016) == source
```

## The exact supported language

Keep the preamble through `int main() {` exactly as shown. It includes
`<iostream>`, `<string>`, and `<vector>`, declares all variables globally,
and defines `f`, `clamp`, and `max2`. In `main`, zero or more statements
precede a required final `return <integer-expression>;`.

The grammar uses separate rules for each expression type. It doesn't
infer C++ types or allow implicit alternatives.

- Integers use the variables `a`, `b`, `c`, `i`, `j`, `n`, `x`, `p`, `sum`,
  `idx`, `tmp`, `acc`, `count`, `total`, `value`, `result`, `counter`, and
  `balance`. Decimal literals range from `0` to `9999` without signs or
  leading zeroes. Expressions can call `f(...)`, `clamp(...)`, and
  `max2(..., ...)`, use `(int)data.size()` or `(int)items.size()`, and
  include conditionals such as `(a < b ? 1 : 2)`.
- Doubles use `ratio`, `delta`, and `avg`. Literals have one digit before
  the decimal point and one or two after it, as in `0.0`, `7.5`, and
  `9.99`. Both integers and doubles support `+`, `-`, `*`, and parentheses.
- Strings use `msg`, `name`, and `line`. Literals can be empty or contain
  lowercase ASCII letters and spaces. Concatenation starts with a string
  variable, as in `name + " says " + msg`.
- Conditions compare integers with `<`, `>`, `==`, `!=`, `<=`, or `>=`, or
  test `.empty()` on a vector. They allow parentheses, negation, and
  right-recursive chains of `&&` and `||`.

Statements in `main` and the first level of nested blocks can assign
integers, doubles, and strings with `=` or `+=`. Integers also allow
`-=`, `*=`, and postfix `++`. Vectors support `push_back` and `clear`.
Output takes the form `std::cout << (...) << std::endl` with an integer
or string expression.

Control flow includes `if`, `if`/`else`, `while`, and two `for` headers,
`for (i = 0; i < <literal>; i++)` and `for (j = 0; j < <literal>; j++)`.
Each block needs at least one statement. Control flow can nest two
levels below `main`. The innermost level allows only integer `=`, `+=`,
and `++`, double `=`, string `+=`, vector `push_back`, and output.
The nesting bound keeps the number of programs finite at each weight.

## Canonical spelling

Use LF (`\n`) line endings with one final LF. Indent by two, four, or
six ASCII spaces according to nesting depth. Match the grammar's spacing
around operators, commas, and braces. Always put output expressions in
parentheses. Omit blank lines, tabs, comments, and trailing spaces.

This body fits the fixed wrapper.

```cpp
  if (!(a < b) || data.empty()) {
    a = max2(1, 2);
  }
  msg += name + " says hi";
  return clamp(a);
```

The grammar rejects each of these lines, even without the comments.

```cpp
    return 0;       // four spaces instead of two
  int local = 0;    // local declaration
  return -1;        // signed literal
  return a / b;     // division
  msg = "Hello";    // uppercase letter
  if (a < b) {}     // empty block
  data[0] = 1;      // indexing
```

The grammar also excludes user-defined names and functions, extra
headers, namespaces, classes, templates beyond the fixed vectors,
pointers, references, arrays, exceptions, lambdas, character literals,
raw or escaped strings, stream input, arbitrary function calls, and any
other construct outside the listed rules.

## Errors and limits

`rank()` takes a `str`. `unrank()` takes a non-negative `int` and rejects
`bool`. Wrong types raise `TypeError` and negative indices raise `ValueError`.

Bijectioneer limits the search to 200,000 units of structural weight.
This limit is specific to the implementation. Large ranks can still take
a long time to process and produce large programs.

- If the source falls outside the grammar or exceeds the weight limit,
  `rank()` raises `CppError` with
  `program is not in Bijectioneer's supported C++ space`.
- If the search reaches the limit without finding the index, `unrank()`
  raises `CppError` with `index exceeds the supported C++ search limit`.

Changing the indentation alone can trigger the first error.

```python
from bijectioneer.formats import Cpp, CppError

cpp = Cpp()
source = cpp.unrank(0).replace("  return 0;", "    return 0;")
try:
    cpp.rank(source)
except CppError as error:
    print(error)
```

## Compilation, execution, and fuzzing safety

The grammar targets complete programs that compile and link with a
conforming compiler and the three standard headers. Bijectioneer doesn't
compile or run the code or verify optimizer behavior. `unrank()` is
deterministic and provides no secrecy or entropy.

Treat generated source as untrusted. Programs can loop forever, flood
output, exhaust memory by growing a vector, or trigger undefined
behavior such as signed integer overflow. Compile and run fuzz cases in
isolated processes with limits on wall time, CPU, memory, files, and
output. Use established compiler fuzzers and sanitizers alongside these
cases for coverage beyond this subset.

## Tests

Run the format tests from the repository root.

```text
PYTHONPATH=src python3 -m unittest \
  bijectioneer.formats.cpp.test_functional -v
```

They check the examples, grammar productions, exact ranks, round trips,
formatting, rejected programs, API errors, and loading the packaged grammar.

## Rank/unrank benchmark

[`benchmark.py`](benchmark.py) uses the [shared runner](../../../../docs/format-benchmarks.md)
to sample deterministic ranks from zero up to the requested bit length.
It warms up both operations, times each separately, and checks that every
program maps back to its original rank.

Try two values for a quick check.

```text
PYTHONPATH=src python3 -m bijectioneer.formats.cpp.benchmark \
  --count 2 --max-index-bits 16 --chunk-size 1
```

The default run uses 100 values up to 64 bits long.

```text
PYTHONPATH=src python3 -m bijectioneer.formats.cpp.benchmark
```

For a larger run, try 1,000 values up to 256 bits long.

```text
PYTHONPATH=src python3 -m bijectioneer.formats.cpp.benchmark \
  --count 1000 --max-index-bits 256 --chunk-size 100
```

At high indices, `rank()` is usually much slower than `unrank()`.
Ranking parses the source and counts programs at preceding weights.
Unranking follows one derivation. See the [CFG guide](../../../../docs/cfg.md).

The report gives operations per second, average source length, and timing
variation across chunks. Measure throughput on your target hardware and
Python build.
