"""Rank email addresses, card numbers and C++ programs."""

from bijectioneer.formats import (
    Cpp,
    FinitePrefix,
    FormatError,
    card_number_syntax,
    email_address,
    get_format,
)


def main() -> None:
    for label, language, value in (
        ("email address", email_address, "alice@example.com"),
        ("card number", card_number_syntax, "4111111111111111"),
    ):
        index = language.rank(value)
        assert language.unrank(index) == value
        print(f"{label:14} rank={index} value={value}")

    address = email_address.unrank(10**12)
    assert email_address.rank(address) == 10**12
    print("email address at rank 10**12:", address)

    number = card_number_syntax.unrank(10**14)
    assert card_number_syntax.rank(number) == 10**14
    print("card number at rank 10**14:", number)

    programs = Cpp()
    program = programs.unrank(42)
    assert programs.rank(program) == 42
    print("C++ program at rank 42 ends with:", program.splitlines()[-2].strip())

    # The prefix inherits the pinned identity. See examples/versioned_formats.py.
    addresses = FinitePrefix(get_format("email_address", version=1), cardinality=10**6)
    assert addresses.unrank(730) == "a@b.cc"
    assert addresses.rank("a@b.cc") == 730
    print("email prefix fingerprint:", addresses.fingerprint.hex())

    try:
        email_address.rank("not an address")
    except FormatError as error:
        print("invalid address rejected:", error)


if __name__ == "__main__":
    main()
