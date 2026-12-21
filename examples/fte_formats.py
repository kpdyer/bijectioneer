"""Encrypt bytes and card numbers with libfte."""

import os

from bijectioneer.formats import FinitePrefix, get_format


def main() -> None:
    try:
        import fte
    except ModuleNotFoundError as error:
        if error.name != "fte":
            raise
        print(
            "Install the optional 'fte' extra with "
            "python -m pip install 'bijectioneer[fte]'"
        )
        return

    # The default mode authenticates bytes. Preserve the C++ source exactly,
    # including whitespace. Don't compile or run it.
    programs = FinitePrefix(get_format("cpp", version=1), cardinality=2**512)
    authenticated: fte.FTE[bytes, str] = fte.FTE(
        output_format=programs, key=os.urandom(32)
    )
    message = b"hello from libfte"
    source = authenticated.encrypt(message)
    assert source.startswith("#include ")
    assert authenticated.decrypt(source) == message
    print(f"authenticated: {len(message)} bytes -> {len(source)} C++ characters")

    # FF1 is deterministic and unauthenticated. Use a separate key.
    # The first 10**12 ranks are exactly the 13-digit Visa profile.
    cards = FinitePrefix(get_format("card_number_syntax", version=1), cardinality=10**12)
    in_place = fte.FTE(
        input_format=cards, output_format=cards, cipher="ff1", key=os.urandom(16)
    )
    plaintext = "4111111111111"
    tweak = b"cards.number"
    protected = in_place.encrypt(plaintext, tweak=tweak)
    assert len(protected) == 13 and protected.startswith("4")
    assert in_place.decrypt(protected, tweak=tweak) == plaintext
    print(f"equal formats: {plaintext} -> {protected} -> {plaintext}")

    addresses = FinitePrefix(get_format("email_address", version=1), cardinality=10**13)
    cross_format = fte.FTE(
        input_format=cards, output_format=addresses, cipher="ff1", key=os.urandom(16)
    )
    tweak = b"export-token"
    covertext = cross_format.encrypt(plaintext, tweak=tweak)
    assert "@" in covertext
    assert cross_format.decrypt(covertext, tweak=tweak) == plaintext
    print(f"cross format:  {plaintext} -> {covertext} -> {plaintext}")


if __name__ == "__main__":
    main()
