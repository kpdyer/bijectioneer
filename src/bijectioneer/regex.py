"""Rank and unrank the strings in a regular language.

The compiler determinizes an epsilon-NFA, so each matching string has
one rank even when several paths accept it.
"""

from __future__ import annotations

import bisect
from collections import deque
from collections.abc import Iterable, Set
from typing import Any

from ._api import RankError


__all__ = ["Regex", "RegexComplexityError", "RegexError", "RegexSyntaxError"]


# ASCII code-point order is also the default shortlex character order.
_ASCII = "".join(chr(codepoint) for codepoint in range(128))
_ASCII_DIGITS = frozenset("0123456789")
_ASCII_WORD = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
)
_ASCII_SPACE = frozenset(" \t\n\v\f\r")
_SIMPLE_ESCAPES = {
    "a": "\a",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
}
_MAX_REPEAT = 10_000
_MAX_PATTERN_LENGTH = 4_096
_MAX_NESTING = 64
_MAX_ALPHABET_SIZE = 1_024
_MAX_NFA_STATES = 8_192
_MAX_DFA_STATES = 4_096
_MAX_DFA_TRANSITION_CELLS = 262_144
_MAX_DETERMINIZATION_WORK = 5_000_000
_MAX_CLOSURE_CACHE_ENTRIES = 4_096
# Cache at least this many rows. Smaller automata can keep more rows
# within the word budget. Longer operations use temporary tables.
_MIN_CACHED_LENGTH = 1_024
_CACHE_WORD_BUDGET = 200_000_000


class RegexError(RankError):
    """Raised when a value or index is outside a regex language."""


class RegexSyntaxError(ValueError):
    """Raised when a pattern is not in Bijectioneer's regular subset."""


class RegexComplexityError(RegexSyntaxError):
    """Raised when compiling a pattern would exceed a safety limit."""


# AST nodes are private tuples.  Their first item is one of empty, chars,
# concat, alt, or repeat.
_Node = tuple[Any, ...]
_CountTable = tuple[tuple[tuple[int, ...], ...], tuple[int, ...]]


def _empty() -> _Node:
    return ("empty",)


def _chars(characters: Iterable[str]) -> _Node:
    return ("chars", frozenset(characters))


def _concat(parts: list[_Node]) -> _Node:
    if not parts:
        return _empty()
    if len(parts) == 1:
        return parts[0]
    return ("concat", tuple(parts))


def _alternate(branches: list[_Node]) -> _Node:
    if len(branches) == 1:
        return branches[0]
    return ("alt", tuple(branches))


def _is_escaped(text: str, position: int) -> bool:
    backslashes = 0
    position -= 1
    while position >= 0 and text[position] == "\\":
        backslashes += 1
        position -= 1
    return bool(backslashes % 2)


class _Parser:
    def __init__(self, pattern: str, alphabet: tuple[str, ...]) -> None:
        self.alphabet = alphabet
        self.universe = frozenset(alphabet)

        # Full matches make outer anchors redundant.
        if pattern.startswith("^"):
            pattern = pattern[1:]
        if pattern.endswith("$") and not _is_escaped(pattern, len(pattern) - 1):
            pattern = pattern[:-1]
        self.pattern = pattern
        self.position = 0
        self.nesting = 0

    def error(self, message: str, position: int | None = None) -> RegexSyntaxError:
        offset = self.position if position is None else position
        return RegexSyntaxError(f"{message} at position {offset}")

    def complexity(
        self, message: str, position: int | None = None
    ) -> RegexComplexityError:
        offset = self.position if position is None else position
        return RegexComplexityError(f"{message} at position {offset}")

    def peek(self) -> str | None:
        if self.position == len(self.pattern):
            return None
        return self.pattern[self.position]

    def take(self) -> str:
        character = self.pattern[self.position]
        self.position += 1
        return character

    def parse(self) -> _Node:
        node = self.parse_alternation()
        if self.position != len(self.pattern):
            if self.peek() == ")":
                raise self.error("unmatched ')'")
            raise self.error("unexpected character")
        return node

    def parse_alternation(self) -> _Node:
        branches = [self.parse_concatenation()]
        while self.peek() == "|":
            self.take()
            branches.append(self.parse_concatenation())
        return _alternate(branches)

    def parse_concatenation(self) -> _Node:
        parts: list[_Node] = []
        while (character := self.peek()) is not None and character not in "|)":
            if character in "*+?{}":
                raise self.error("quantifier has no preceding expression")
            parts.append(self.parse_quantifier(self.parse_atom()))
        return _concat(parts)

    def parse_atom(self) -> _Node:
        character = self.take()
        if character == "(":
            if self.nesting >= _MAX_NESTING:
                raise self.complexity(
                    f"group nesting exceeds {_MAX_NESTING}", self.position - 1
                )
            self.nesting += 1
            if self.peek() == "?":
                self.take()
                if self.peek() != ":":
                    raise self.error("only non-capturing '(?:...)' groups are supported")
                self.take()
            contents = self.parse_alternation()
            if self.peek() != ")":
                raise self.error("unterminated group")
            self.take()
            self.nesting -= 1
            return contents
        if character == "[":
            return self.parse_class()
        if character == ".":
            return _chars(self.universe)
        if character == "\\":
            characters, scalar = self.parse_escape(in_class=False)
            if scalar is not None:
                self.require_literal_in_alphabet(scalar, self.position - 1)
            return _chars(characters & self.universe)
        if character in "^$":
            raise self.error("anchors are supported only at the outside", self.position - 1)
        self.require_literal_in_alphabet(character, self.position - 1)
        return _chars({character})

    def require_literal_in_alphabet(self, character: str, position: int) -> None:
        if character not in self.universe:
            raise self.error(
                f"literal {character!r} is not in the alphabet",
                position,
            )

    def parse_quantifier(self, atom: _Node) -> _Node:
        character = self.peek()
        if character not in ("?", "*", "+", "{"):
            return atom

        self.take()
        if character == "?":
            minimum, maximum = 0, 1
        elif character == "*":
            minimum, maximum = 0, None
        elif character == "+":
            minimum, maximum = 1, None
        else:
            minimum, maximum = self.parse_braced_repeat()

        # Greediness affects neither membership nor shortlex order.
        if self.peek() == "?":
            self.take()
        if self.peek() in ("?", "*", "+", "{"):
            raise self.error("multiple repeat operators")
        return ("repeat", atom, minimum, maximum)

    def parse_repeat_count(self) -> int:
        start = self.position
        count = 0
        while (digit := self.peek()) is not None and digit.isdecimal():
            self.take()
            count = count * 10 + int(digit)
            if count > _MAX_REPEAT:
                raise self.complexity(f"repeat bound exceeds {_MAX_REPEAT}")
        if self.position == start:
            raise self.error("expected a repeat count")
        return count

    def parse_braced_repeat(self) -> tuple[int, int | None]:
        minimum = self.parse_repeat_count()
        maximum: int | None = minimum
        if self.peek() == ",":
            self.take()
            maximum = None if self.peek() == "}" else self.parse_repeat_count()
        if self.peek() != "}":
            raise self.error("unterminated repeat")
        self.take()

        if maximum is not None and maximum < minimum:
            raise self.error("repeat upper bound is smaller than its lower bound")
        return minimum, maximum

    def parse_class(self) -> _Node:
        negate = self.peek() == "^"
        if negate:
            self.take()

        found: set[str] = set()
        first = True
        while True:
            if self.peek() is None:
                raise self.error("unterminated character class")
            if self.peek() == "]" and not first:
                self.take()
                break

            left_set, left_scalar = self.parse_class_item()
            first = False
            if self.peek() == "-" and (
                self.position + 1 >= len(self.pattern)
                or self.pattern[self.position + 1] != "]"
            ):
                self.take()
                if self.peek() is None:
                    raise self.error("unterminated character class")
                _, right_scalar = self.parse_class_item()
                if left_scalar is None or right_scalar is None:
                    raise self.error("character-class range endpoints must be literals")
                if ord(left_scalar) > ord(right_scalar):
                    raise self.error("character-class range is backwards")
                found.update(
                    character
                    for character in self.alphabet
                    if ord(left_scalar) <= ord(character) <= ord(right_scalar)
                )
            else:
                if left_scalar is not None:
                    self.require_literal_in_alphabet(left_scalar, self.position - 1)
                found.update(left_set)

        characters = self.universe.difference(found) if negate else found & self.universe
        return _chars(characters)

    def parse_class_item(self) -> tuple[frozenset[str], str | None]:
        character = self.take()
        if character == "\\":
            return self.parse_escape(in_class=True)
        return frozenset({character}), character

    def parse_escape(self, *, in_class: bool) -> tuple[frozenset[str], str | None]:
        if self.peek() is None:
            raise self.error("trailing backslash")
        position = self.position - 1
        escaped = self.take()

        classes = {
            "d": _ASCII_DIGITS,
            "w": _ASCII_WORD,
            "s": _ASCII_SPACE,
        }
        if escaped in classes:
            return classes[escaped] & self.universe, None
        if escaped in "DWS":
            return self.universe.difference(classes[escaped.lower()]), None
        if escaped == "b":
            if not in_class:
                raise self.error("word-boundary escapes are not supported", position)
            return frozenset({"\b"}), "\b"
        if escaped in _SIMPLE_ESCAPES:
            value = _SIMPLE_ESCAPES[escaped]
            return frozenset({value}), value
        if escaped in "xuU":
            width = {"x": 2, "u": 4, "U": 8}[escaped]
            end = self.position + width
            digits = self.pattern[self.position : end]
            if len(digits) != width or any(
                digit not in "0123456789abcdefABCDEF" for digit in digits
            ):
                raise self.error("invalid hexadecimal escape", position)
            self.position = end
            try:
                value = chr(int(digits, 16))
            except ValueError:
                raise self.error("invalid Unicode escape", position) from None
            return frozenset({value}), value
        if escaped.isdigit():
            raise self.error("backreferences and numeric escapes are not supported", position)
        if escaped.isalpha() or escaped == "_":
            raise self.error("unknown escape", position)

        # Escaping punctuation always quotes it as a literal.
        return frozenset({escaped}), escaped


class _NFA:
    def __init__(self, alphabet: frozenset[str]) -> None:
        self.alphabet = alphabet
        self.epsilon: list[set[int]] = []
        self.transitions: list[list[tuple[frozenset[str], int]]] = []

    def state(self) -> int:
        result = len(self.epsilon)
        if result >= _MAX_NFA_STATES:
            raise RegexComplexityError(
                f"compiled NFA exceeds {_MAX_NFA_STATES} states"
            )
        self.epsilon.append(set())
        self.transitions.append([])
        return result

    def compile(self, node: _Node) -> tuple[int, int]:
        kind = node[0]
        if kind == "empty":
            start, end = self.state(), self.state()
            self.epsilon[start].add(end)
            return start, end
        if kind == "chars":
            start, end = self.state(), self.state()
            characters = node[1] & self.alphabet
            if characters:
                self.transitions[start].append((characters, end))
            return start, end
        if kind == "concat":
            parts = node[1]
            start, end = self.compile(parts[0])
            for part in parts[1:]:
                next_start, next_end = self.compile(part)
                self.epsilon[end].add(next_start)
                end = next_end
            return start, end
        if kind == "alt":
            start, end = self.state(), self.state()
            for branch in node[1]:
                branch_start, branch_end = self.compile(branch)
                self.epsilon[start].add(branch_start)
                self.epsilon[branch_end].add(end)
            return start, end
        if kind == "repeat":
            return self.compile_repeat(node[1], node[2], node[3])
        raise AssertionError(f"unknown AST node: {kind}")

    def compile_repeat(
        self, child: _Node, minimum: int, maximum: int | None
    ) -> tuple[int, int]:
        start = end = self.state()
        for _ in range(minimum):
            child_start, child_end = self.compile(child)
            self.epsilon[end].add(child_start)
            end = child_end

        if maximum is None:
            final = self.state()
            child_start, child_end = self.compile(child)
            self.epsilon[end].update((final, child_start))
            self.epsilon[child_end].update((final, child_start))
            return start, final

        for _ in range(maximum - minimum):
            optional_end = self.state()
            child_start, child_end = self.compile(child)
            self.epsilon[end].update((optional_end, child_start))
            self.epsilon[child_end].add(optional_end)
            end = optional_end
        return start, end


def _epsilon_closure(nfa: _NFA, states: Iterable[int]) -> frozenset[int]:
    closure = set(states)
    pending = list(closure)
    while pending:
        state = pending.pop()
        for destination in nfa.epsilon[state]:
            if destination not in closure:
                closure.add(destination)
                pending.append(destination)
    return frozenset(closure)


def _determinize(
    nfa: _NFA,
    start: int,
    accept: int,
    alphabet: tuple[str, ...],
) -> tuple[tuple[tuple[int, ...], ...], frozenset[int]]:
    initial = _epsilon_closure(nfa, (start,))
    ids = {initial: 0}
    subsets = [initial]
    rows: list[tuple[int, ...]] = []
    accepting: set[int] = set()
    closure_cache: dict[frozenset[int], int] = {}
    work = 0

    position = 0
    while position < len(subsets):
        if (position + 1) * len(alphabet) > _MAX_DFA_TRANSITION_CELLS:
            raise RegexComplexityError(
                "compiled DFA exceeds "
                f"{_MAX_DFA_TRANSITION_CELLS} transition cells"
            )
        subset = subsets[position]
        if accept in subset:
            accepting.add(position)
        # All symbols examine the same states and edges. Scatter once per
        # subset, while preserving the documented work charge for every symbol.
        edges = [edge for state in subset for edge in nfa.transitions[state]]
        cost = len(subset) + len(edges)
        work += cost * len(alphabet)
        if work > _MAX_DETERMINIZATION_WORK:
            raise RegexComplexityError(
                "DFA determinization exceeds "
                f"{_MAX_DETERMINIZATION_WORK} work units"
            )
        by_char: dict[str, set[int]] = {}
        for chars, dest in edges:
            for character in chars:
                targets = by_char.get(character)
                if targets is None:
                    by_char[character] = {dest}
                else:
                    targets.add(dest)
        row: list[int] = []
        previous: set[int] | None = None
        for character in alphabet:
            destinations = by_char.get(character)
            if not destinations:
                previous = None
                row.append(-1)
                continue
            # Adjacent symbols in a character class often share a closure.
            if destinations == previous:
                row.append(row[-1])
                continue
            previous = destinations
            destination_key = frozenset(destinations)
            destination_id = closure_cache.get(destination_key)
            if destination_id is not None:
                row.append(destination_id)
                continue
            destination_subset = _epsilon_closure(nfa, destination_key)
            destination_id = ids.get(destination_subset)
            if destination_id is None:
                if len(subsets) >= _MAX_DFA_STATES:
                    raise RegexComplexityError(
                        f"compiled DFA exceeds {_MAX_DFA_STATES} states"
                    )
                if (len(subsets) + 1) * len(alphabet) > _MAX_DFA_TRANSITION_CELLS:
                    raise RegexComplexityError(
                        "compiled DFA exceeds "
                        f"{_MAX_DFA_TRANSITION_CELLS} transition cells"
                    )
                destination_id = len(subsets)
                ids[destination_subset] = destination_id
                subsets.append(destination_subset)
            if len(closure_cache) < _MAX_CLOSURE_CACHE_ENTRIES:
                closure_cache[destination_key] = destination_id
            row.append(destination_id)
        rows.append(tuple(row))
        position += 1

    return tuple(rows), frozenset(accepting)


def _group_transitions(
    transitions: tuple[tuple[int, ...], ...],
) -> tuple[tuple[tuple[int, int], ...], ...]:
    """Collapse parallel transitions into (destination, multiplicity) pairs."""

    grouped: list[tuple[tuple[int, int], ...]] = []
    for row in transitions:
        counts: dict[int, int] = {}
        for destination in row:
            if destination >= 0:
                counts[destination] = counts.get(destination, 0) + 1
        grouped.append(tuple(counts.items()))
    return tuple(grouped)


def _language_bounds(
    transitions: tuple[tuple[int, ...], ...],
    accepting: frozenset[int],
    grouped: tuple[tuple[tuple[int, int], ...], ...] | None = None,
) -> tuple[int | None, int | None]:
    """Return (maximum length, cardinality), or (None, None) if infinite."""

    if grouped is None:
        grouped = _group_transitions(transitions)
    # Retain multiplicity per destination. Parallel characters share a target
    # state, yet each contributes a distinct set of accepted strings.
    reverse: list[list[tuple[int, int]]] = [[] for _ in transitions]
    for source, edges in enumerate(grouped):
        for destination, multiplicity in edges:
            reverse[destination].append((source, multiplicity))

    # Only edges that can reach an accepting state affect the bounds.
    relevant = set(accepting)
    remaining = [0] * len(transitions)
    pending = list(accepting)
    while pending:
        state = pending.pop()
        for predecessor, _multiplicity in reverse[state]:
            remaining[predecessor] += 1
            if predecessor not in relevant:
                relevant.add(predecessor)
                pending.append(predecessor)

    if 0 not in relevant:
        return -1, 0

    # Count accepted suffixes from leaves back to the start state.
    # Every accepting state contributes the empty suffix.
    counts = [int(state in accepting) for state in range(len(transitions))]
    lengths = [0] * len(transitions)
    queue = deque(state for state in relevant if remaining[state] == 0)
    processed = 0
    while queue:
        state = queue.popleft()
        processed += 1
        state_count = counts[state]
        next_length = lengths[state] + 1
        for predecessor, multiplicity in reverse[state]:
            counts[predecessor] += multiplicity * state_count
            if next_length > lengths[predecessor]:
                lengths[predecessor] = next_length
            remaining[predecessor] -= 1
            if remaining[predecessor] == 0:
                queue.append(predecessor)
    if processed != len(relevant):
        # All DFA states are reachable, so a remaining cycle is productive.
        return None, None
    return lengths[0], counts[0]


def _normalize_alphabet(alphabet: str | Iterable[str]) -> tuple[str, ...]:
    if isinstance(alphabet, Set):
        raise TypeError("alphabet must be ordered; sets and set-like values are not allowed")
    try:
        iterator = iter(alphabet)
    except TypeError:
        raise TypeError("alphabet must be a string or an iterable of characters") from None

    characters: list[str] = []
    seen: set[str] = set()
    for character in iterator:
        if not isinstance(character, str) or len(character) != 1:
            raise TypeError("each alphabet item must be a one-character string")
        if character in seen:
            raise ValueError("alphabet characters must be unique")
        if len(characters) >= _MAX_ALPHABET_SIZE:
            raise RegexComplexityError(
                f"alphabet exceeds {_MAX_ALPHABET_SIZE} characters"
            )
        seen.add(character)
        characters.append(character)
    return tuple(characters)


class Regex:
    """Rank whole strings by length, then by character order in ``alphabet``.

    The compiler accepts up to 4,096 pattern characters, 64 nested groups,
    1,024 alphabet characters, 8,192 NFA states, 4,096 DFA states, 262,144 DFA
    transition cells, and 5,000,000 determinization work units. For each
    alphabet character, it charges one unit per NFA state and outgoing
    transition examined. Exceeding a limit raises :class:`RegexComplexityError`.
    """

    __slots__ = (
        "_alphabet",
        "_alphabet_indices",
        "_accepting",
        "_cache_length_limit",
        "_cardinality",
        "_state",
        "_uniform",
        "_byte_table",
        "_maximum_length",
        "_pattern",
        "_grouped",
        "_sparse",
        "_transitions",
    )

    def __init__(
        self,
        pattern: str,
        *,
        alphabet: str | Iterable[str] = _ASCII,
    ) -> None:
        if not isinstance(pattern, str):
            raise TypeError("pattern must be a string")
        if len(pattern) > _MAX_PATTERN_LENGTH:
            raise RegexComplexityError(
                f"pattern exceeds {_MAX_PATTERN_LENGTH} characters"
            )
        chars = _normalize_alphabet(alphabet)
        tree = _Parser(pattern, chars).parse()
        nfa = _NFA(frozenset(chars))
        start, accept = nfa.compile(tree)
        transitions, accepting = _determinize(nfa, start, accept, chars)

        self._pattern = pattern
        self._alphabet = chars
        self._alphabet_indices = {
            character: index for index, character in enumerate(chars)
        }
        grouped = _group_transitions(transitions)
        self._grouped = grouped
        self._transitions = transitions
        self._accepting = accepting
        self._maximum_length, self._cardinality = _language_bounds(
            transitions, accepting, grouped
        )
        # Each row stores one integer per state.
        self._cache_length_limit = max(
            _MIN_CACHED_LENGTH,
            int((_CACHE_WORD_BUDGET / max(1, len(transitions))) ** 0.5),
        )
        # Publish rows and cumulative totals together so concurrent readers
        # see a consistent snapshot. Totals give O(1) offsets for rank()
        # and O(log n) length lookup for unrank().
        base_row = tuple(
            1 if state in accepting else 0 for state in range(len(transitions))
        )
        self._state: _CountTable = ((base_row,), (base_row[0],))
        # A common destination lets us multiply or divide once per symbol.
        self._uniform = tuple(
            row[0] if len(set(row)) == 1 else None for row in transitions
        )
        # Keep valid transitions in alphabet order to skip rejected symbols.
        self._sparse = tuple(
            tuple(
                (symbol, destination)
                for symbol, destination in enumerate(row)
                if destination >= 0
            )
            for row in transitions
        )
        # For byte alphabets, translate all symbol indices in one pass.
        self._byte_table = (
            bytes(map(ord, chars)).ljust(256, b"\x00")
            if len(chars) <= 256 and all(ord(c) < 256 for c in chars)
            else b""
        )

    @property
    def pattern(self) -> str:
        """The source pattern."""

        return self._pattern

    @property
    def alphabet(self) -> str:
        """The alphabet in its shortlex ordering."""

        return "".join(self._alphabet)

    @property
    def cardinality(self) -> int | None:
        """The exact number of distinct strings, or None for an infinite language."""

        return self._cardinality

    def __repr__(self) -> str:
        if self._alphabet == tuple(_ASCII):
            return f"{type(self).__name__}({self._pattern!r})"
        return f"{type(self).__name__}({self._pattern!r}, alphabet={self.alphabet!r})"

    def _table(self, length: int = 0, *, min_count: int = 0) -> _CountTable:
        """Count suffixes through a given length or number of accepted strings."""

        snapshot = self._state
        cached_rows, cached_totals = snapshot
        if length < len(cached_rows) and min_count <= cached_totals[-1]:
            return snapshot

        grouped = self._grouped
        rows = list(cached_rows)
        totals = list(cached_totals)
        while len(rows) <= length or totals[-1] < min_count:
            previous = rows[-1]
            row = tuple(
                sum(
                    previous[destination] * multiplicity
                    for destination, multiplicity in edges
                )
                for edges in grouped
            )
            rows.append(row)
            totals.append(totals[-1] + row[0])

        table = tuple(rows), tuple(totals)
        if len(self._state[0]) < len(rows) <= self._cache_length_limit + 1:
            self._state = table
        return table

    def rank(self, value: str) -> int:
        """Return the zero-based shortlex rank of ``value``."""

        if not isinstance(value, str):
            raise TypeError("value must be a string")

        get_index = self._alphabet_indices.get
        transitions = self._transitions
        uniform = self._uniform
        sparse = self._sparse
        length = len(value)
        if self._maximum_length is not None and length > self._maximum_length:
            raise RegexError("value is not in the regex language")
        cache, cumulative = self._table(length)
        # All shorter strings precede this one.
        offset = cumulative[length - 1] if length > 0 else 0

        # Add the smaller tail terms first to keep most additions narrow.
        terms: list[int] = []
        append = terms.append
        state = 0
        suffix = length - 1
        for character in value:
            character_index = get_index(character, -1)
            if character_index < 0:
                raise RegexError("value is not in the regex language")
            remaining = cache[suffix]
            suffix -= 1
            single = uniform[state]
            if single is not None:
                if single >= 0 and character_index:
                    append(remaining[single] * character_index)
            else:
                # Count suffixes for earlier symbols without slicing the row.
                partial = 0
                for edge_index, destination in sparse[state]:
                    if edge_index >= character_index:
                        break
                    partial += remaining[destination]
                if partial:
                    append(partial)
            state = transitions[state][character_index]
            if state < 0:
                raise RegexError("value is not in the regex language")
        if state not in self._accepting:
            raise RegexError("value is not in the regex language")
        return offset + sum(reversed(terms))

    def unrank(self, index: int) -> str:
        """Return the string at zero-based shortlex ``index``."""

        if type(index) is not int:
            raise TypeError("index must be an integer")
        if index < 0:
            raise ValueError("index must be non-negative")

        if self._cardinality is not None and index >= self._cardinality:
            raise RegexError("index exceeds the finite regex language")

        cache, cumulative = self._table(min_count=index + 1)
        length = bisect.bisect_right(cumulative, index)
        remaining = index - cumulative[length - 1] if length else index
        uniform = self._uniform
        sparse = self._sparse
        buffer = bytearray(length) if self._byte_table else None
        characters: list[str] = []
        alphabet = self._alphabet
        state = 0
        for position in range(length):
            suffix = cache[length - position - 1]
            single = uniform[state]
            if single is not None and single >= 0:
                # A valid rank always has at least one suffix from this state.
                character_index, remaining = divmod(remaining, suffix[single])
                state = single
            else:
                for character_index, destination in sparse[state]:
                    block = suffix[destination]
                    if remaining < block:
                        break
                    remaining -= block
                state = destination
            if buffer is None:
                characters.append(alphabet[character_index])
            else:
                buffer[position] = character_index

        if buffer is None:
            return "".join(characters)
        return buffer.translate(self._byte_table).decode("latin-1")
