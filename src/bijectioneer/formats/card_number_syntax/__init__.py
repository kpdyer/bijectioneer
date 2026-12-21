"""Card number syntax by length and issuer prefix, without a checksum."""

from .._regex import RegexFormat


# Group the documented prefixes by total length and prefix width.
# Each row gives the total digits, prefix digits, and allowed prefixes.
_PREFIXES = (
    (13, 1, "4"),
    (14, 2, "36|38"),
    (14, 3, "30[0-5]"),
    (15, 2, "34|37"),
    (15, 4, "1800|2131"),
    (16, 1, "4"),
    (16, 2, "2[3-6]|35|5[1-5]|65"),
    (16, 3, "22[3-9]|27[0-1]"),
    (16, 4, "222[1-9]|2720|6011"),
)

#: The prefix groups are disjoint, so their counts add up.
CARDINALITY = 2_224_800_000_000_000

card_number_syntax = RegexFormat(
    "card_number_syntax",
    "|".join(
        f"({prefixes})[0-9]{{{length - width}}}"
        for length, width, prefixes in _PREFIXES
    ),
    "0123456789",
)

__all__ = ["CARDINALITY", "card_number_syntax"]
