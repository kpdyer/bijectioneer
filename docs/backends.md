# Writing a Bijectioneer backend

Implement `rank(value) -> int` and `unrank(index) -> value` to satisfy
`Bijection`, a runtime-checkable structural protocol. You don't need to
inherit or register anything. Call both methods positionally so backends
can choose their own parameter names.

Document a deterministic ordering with a unique index for each value.
Every member must satisfy `unrank(rank(value)) == value` and every valid
index must satisfy `rank(unrank(index)) == index`.

## Complete non-string example

[`Squares`](../examples/custom_backend.py) ranks non-negative perfect squares
by their integer roots.

```python
from math import isqrt

from bijectioneer import Bijection, RankError


class SquareError(RankError):
    pass


class Squares:
    def rank(self, value: int) -> int:
        if type(value) is not int:
            raise TypeError("value must be an integer")
        if value < 0:
            raise SquareError("value must be non-negative")
        root = isqrt(value)
        if root * root != value:
            raise SquareError("value is not a perfect square")
        return root

    def unrank(self, index: int) -> int:
        if type(index) is not int:
            raise TypeError("index must be an integer")
        if index < 0:
            raise ValueError("index must be non-negative")
        return index * index


squares = Squares()
assert isinstance(squares, Bijection)
assert squares.unrank(12) == 144
assert squares.rank(144) == 12
```

## Validation and errors

Indices and `rank()` results must be non-negative and have exact type `int`.
Reject booleans. Raise `TypeError` for wrong types, `ValueError` for negative
indices, and a `RankError` subclass for nonmembers or exhausted ranks.

The protocol requires only `rank()` and `unrank()`. If you know the finite
size, expose it as an integer `cardinality` so `FinitePrefix` can reject
oversized requests at construction. For counts by weight, accept an explicit
bound as [`UnambiguousCfg.count_up_to()`](cfg.md) does.

## Choosing an implementation

- Use [`Regex`](regex.md) for finite-state constraints. Its deterministic
  automaton counts each string once, even when alternatives overlap.
  It sorts by length, then alphabetically.
- Use [`UnambiguousCfg`](cfg.md) for recursive text with one derivation per
  string. It orders strings by terminal weight, production order, then
  left-to-right weight distribution.
- Write a custom backend for other value types or counting algorithms.

Hide implementation details behind the two methods. For example, the
[C++ format](../src/bijectioneer/formats/cpp/README.md) loads a private
grammar while callers work with complete source strings.

## Tests and compatibility

Test both methods on known ranks, large indices, representative values,
duplicates, nonmembers, and invalid types. Check every rank in small
languages. Test concurrent calls if instances share caches. Document
membership, ordering, cardinality or search limits, complexity, and
assumptions.

Keep each catalog format's code, versions, documentation, functional tests,
and benchmark in one package. See [CONTRIBUTING.md](../CONTRIBUTING.md)
for layout and checks. Read the [stability contract](stability.md) before
changing a published ordering.
