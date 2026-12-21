"""Shared protocol and errors for ranking backends."""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable


__all__ = ["Bijection", "RankError"]


Value = TypeVar("Value")


class RankError(Exception):
    """Base class for rank() and unrank() domain errors."""


@runtime_checkable
class Bijection(Protocol[Value]):
    """A reversible mapping between values and zero-based indices.

    Both methods must use the same deterministic ordering. Counting is optional.
    """

    def rank(self, value: Value, /) -> int:
        """Return the zero-based index of ``value``."""

        ...

    def unrank(self, index: int, /) -> Value:
        """Return the value at zero-based ``index``."""

        ...
