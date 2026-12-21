"""Rank complete programs in a fixed C++ subset."""

from importlib import resources
from threading import Lock

from bijectioneer._api import RankError
from bijectioneer._grammar import Grammar, LimitExceeded, NotInLanguage


# All instances share one compiled grammar and its counting tables.
_shared_grammar: Grammar | None = None
_shared_grammar_lock = Lock()


def _grammar() -> Grammar:
    global _shared_grammar
    if _shared_grammar is None:
        with _shared_grammar_lock:
            if _shared_grammar is None:
                resource = resources.files(__package__).joinpath("grammar.g")
                _shared_grammar = Grammar.from_text(
                    resource.read_text(encoding="utf-8")
                )
                _shared_grammar._attach_cache("cpp", 1024)
    return _shared_grammar


class CppError(RankError):
    """A program or rank falls outside the C++ format."""


class Cpp:
    __slots__ = ("_grammar",)

    def __init__(self) -> None:
        self._grammar = _grammar()

    def __repr__(self) -> str:
        return "Cpp()"

    def rank(self, value: str) -> int:
        try:
            return self._grammar.rank(value)
        except (LimitExceeded, NotInLanguage):
            raise CppError("program is not in Bijectioneer's supported C++ space") from None

    def unrank(self, index: int) -> str:
        try:
            return self._grammar.unrank(index)
        except LimitExceeded:
            raise CppError("index exceeds the supported C++ search limit") from None


__all__ = ["Cpp", "CppError"]
