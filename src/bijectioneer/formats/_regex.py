"""Shared named wrapper for regex-backed formats."""

from threading import Lock

from bijectioneer.regex import Regex, RegexError

from ._common import FormatError


class RegexFormat:
    __slots__ = ("_alphabet", "_compiled", "_lock", "_name", "_pattern")

    def __init__(self, name: str, pattern: str, alphabet: str) -> None:
        self._name = name
        self._pattern = pattern
        self._alphabet = alphabet
        self._compiled: Regex | None = None
        self._lock = Lock()

    @property
    def cardinality(self) -> int | None:
        """Exact number of matching strings, or None for an infinite language."""
        return self._regex.cardinality

    @property
    def _regex(self) -> Regex:
        # Importing the catalog shouldn't compile every preset's automaton.
        if self._compiled is None:
            with self._lock:
                if self._compiled is None:
                    self._compiled = Regex(self._pattern, alphabet=self._alphabet)
        return self._compiled

    def rank(self, value: str) -> int:
        try:
            return self._regex.rank(value)
        except RegexError:
            raise FormatError(f"value is not in {self._name}") from None

    def unrank(self, index: int) -> str:
        try:
            return self._regex.unrank(index)
        except RegexError:
            raise FormatError(f"index is outside {self._name}") from None

    def __repr__(self) -> str:
        return self._name
