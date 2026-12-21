"""Rank strings in finite and infinite regex languages."""

from bijectioneer import Regex
from bijectioneer.regex import RegexError


def main() -> None:
    references = Regex(r"[A-HJ-NP-Z]{2}-[0-9]{4}")
    assert references.cardinality == 5_760_000
    # Ticket IDs start at 1. The pattern skips I and O.
    for ticket_id, expected in (
        (1, "AA-0000"),
        (80_000, "AH-9999"),
        (80_001, "AJ-0000"),
        (80_043, "AJ-0042"),
        (references.cardinality, "ZZ-9999"),
    ):
        reference = references.unrank(ticket_id - 1)
        assert reference == expected
        assert references.rank(reference) + 1 == ticket_id
        print(f"Ticket {ticket_id:,} has reference {reference}")

    finite = Regex(r"[ab]{1,3}", alphabet="ab")
    assert finite.cardinality == 14
    values = [finite.unrank(i) for i in range(finite.cardinality)]
    assert values == [
        "a", "b", "aa", "ab", "ba", "bb",
        "aaa", "aab", "aba", "abb", "baa", "bab", "bba", "bbb",
    ]
    print("finite shortlex language:", values)

    routes = Regex(r"/(users|posts)/[0-9]{1,3}")
    route = "/users/42"
    index = routes.rank(route)
    assert routes.unrank(index) == route
    print("route rank:", index)

    binary = Regex(r"[01]+", alphabet="10")
    assert binary.cardinality is None
    assert [binary.unrank(i) for i in range(3)] == ["1", "0", "11"]

    try:
        finite.rank("cab")
    except RegexError as error:
        print("nonmember rejected:", error)


if __name__ == "__main__":
    main()
