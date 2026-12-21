"""ASCII email address format."""

from .._regex import RegexFormat


# RFC 5322 ``atext``: the characters allowed in an unquoted local-part atom.
_ATEXT = "[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]"
# RFC 5322 dot-atom: non-empty atoms separated by single dots.
_LOCAL_PART = rf"{_ATEXT}+(\.{_ATEXT}+)*"
# RFC 1035/1123 letter-digit-hyphen label, 1-63 characters, lowercase only.
_LABEL = "[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?"
# Alphabetic top-level label of at least two letters (RFC 3696 section 2).
_TOP_LEVEL = "[a-z]{2,63}"

# Lowercase first keeps low ranks readable. Sort atext specials by ASCII.
_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "!#$%&'*+-/=?^_`{|}~"
    ".@"
)

email_address = RegexFormat(
    "email_address",
    rf"{_LOCAL_PART}@({_LABEL}\.)+{_TOP_LEVEL}",
    _ALPHABET,
)

__all__ = ["email_address"]
