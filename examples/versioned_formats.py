"""Pin a format version for stored ranks and protocols."""

from bijectioneer.formats import (
    FinitePrefix,
    format_names,
    format_versions,
    get_format,
    latest_version,
)


def main() -> None:
    print("catalog:", ", ".join(format_names()))
    name = "email_address"
    print(name, "versions:", format_versions(name), "latest:", latest_version(name))

    addresses = get_format(name, version=1)
    address = "alice@example.com"
    index = addresses.rank(address)
    assert addresses.unrank(index) == address
    print(f"pinned {addresses!r} ranks {address!r} at {index}")

    # The default tracks the latest version. Pin it when storing or sharing ranks.
    assert get_format("cpp").version == latest_version("cpp")

    # The public identity names the ordering across releases.
    cards = get_format("card_number_syntax", version=1)
    assert cards.unrank(42) == "4000000000042"
    print("identity:", cards.identity.decode())

    # The prefix inherits the identity. Its fingerprint also includes the size.
    card_prefix = FinitePrefix(cards, cardinality=10**12)
    assert card_prefix.identity == cards.identity
    print("fingerprint:", card_prefix.fingerprint.hex()[:16], "...")

    # Save the pin with each rank to restore the same ordering later.
    pin = (cards.name, cards.version, cards.parameters)
    name, version, parameters = pin
    assert get_format(name, version=version, **parameters) == cards
    print("pin round trip:", pin)


if __name__ == "__main__":
    main()
