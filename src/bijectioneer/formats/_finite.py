"""Limit a bijection to a fixed number of ranks."""

from __future__ import annotations

import hashlib
from typing import Generic, TypeVar

from bijectioneer import Bijection

from ._common import FormatError
from ._versioning import _CATALOG_PREFIX, VersionedFormat


Value = TypeVar("Value")


class FinitePrefixError(FormatError):
    """Raised when a value or index is outside a finite rank prefix."""


class FinitePrefix(Generic[Value]):
    """Expose the first ``cardinality`` ranks of a bijection as a finite format.

    Ranks keep their original order. The prefix can't exceed a declared
    integer cardinality. Otherwise, check that every rank is available.

    Peers such as deterministic FTE engines must agree on the bijection,
    cardinality, and public ``identity``. The default is the bijection's
    own identity, as supplied by :func:`bijectioneer.formats.get_format`.
    For other bijections, pass nonempty bytes outside the reserved
    ``bijectioneer:format:`` namespace.
    """

    __slots__ = ("_bijection", "_cardinality", "_fingerprint", "_identity")

    def __init__(
        self,
        bijection: Bijection[Value],
        *,
        cardinality: int,
        identity: bytes | None = None,
    ) -> None:
        if isinstance(bijection, type) or not all(
            callable(getattr(bijection, method, None)) for method in ("rank", "unrank")
        ):
            raise TypeError(
                "bijection must be an instance with callable rank() and "
                "unrank() methods"
            )
        if type(cardinality) is not int:
            raise TypeError("cardinality must be an integer")
        if cardinality <= 0:
            raise ValueError("cardinality must be positive")
        capacity = getattr(bijection, "cardinality", None)
        if type(capacity) is int and cardinality > capacity:
            raise ValueError("cardinality exceeds the wrapped bijection's capacity")
        if identity is None:
            identity = getattr(bijection, "identity", None)
            if identity is None:
                raise TypeError(
                    "identity is required unless the wrapped bijection "
                    "provides its own identity bytes"
                )
        if not isinstance(identity, bytes):
            raise TypeError("identity must be bytes")
        if not identity:
            raise ValueError("identity must not be empty")
        if identity.startswith(_CATALOG_PREFIX) and not (
            isinstance(bijection, (VersionedFormat, FinitePrefix))
            and identity == bijection.identity
        ):
            raise ValueError(
                "catalog identities are reserved for the matching get_format() pin"
            )

        width = (cardinality.bit_length() + 7) // 8
        cardinality_bytes = cardinality.to_bytes(width, "big")
        self._bijection = bijection
        self._cardinality = cardinality
        self._identity = identity
        self._fingerprint = hashlib.sha256(
            b"bijectioneer:finite-prefix:v1\x00"
            + len(identity).to_bytes(4, "big")
            + identity
            + len(cardinality_bytes).to_bytes(4, "big")
            + cardinality_bytes
        ).digest()

    @property
    def bijection(self) -> Bijection[Value]:
        """The original bijection."""

        return self._bijection

    @property
    def cardinality(self) -> int:
        """The number of ranks in this prefix."""

        return self._cardinality

    @property
    def fingerprint(self) -> bytes:
        """Stable identifier derived from ``identity`` and ``cardinality``."""

        return self._fingerprint

    @property
    def identity(self) -> bytes:
        """The explicit or inherited identifier for the wrapped ordering."""

        return self._identity

    def rank(self, value: Value, /) -> int:
        """Return ``value``'s rank, rejecting values outside the prefix."""

        index = self._bijection.rank(value)
        if type(index) is not int or index < 0:
            raise FinitePrefixError(
                "wrapped bijection returned an invalid non-negative rank"
            )
        if index >= self._cardinality:
            raise FinitePrefixError("value is outside the finite rank prefix")
        return index

    def unrank(self, index: int, /) -> Value:
        """Return the value at ``index``, rejecting ranks outside the prefix."""

        if type(index) is not int:
            raise TypeError("index must be an integer")
        if index < 0:
            raise ValueError("index must be non-negative")
        if index >= self._cardinality:
            raise FinitePrefixError("index is outside the finite rank prefix")
        return self._bijection.unrank(index)

    def __repr__(self) -> str:
        return (
            f"FinitePrefix({self._bijection!r}, "
            f"cardinality={self._cardinality}, identity={self._identity!r})"
        )


__all__ = ["FinitePrefix", "FinitePrefixError"]
