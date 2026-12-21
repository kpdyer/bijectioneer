"""Catalog formats pair accepted strings with a deterministic rank order.

Each format uses :mod:`bijectioneer.regex` or :mod:`bijectioneer.cfg`
and has its own guide and benchmark.
"""

from .cpp import Cpp, CppError
from .card_number_syntax import card_number_syntax
from .email_address import email_address
from ._finite import FinitePrefix, FinitePrefixError
from ._common import FormatError
from ._versioning import (
    VersionedFormat,
    format_names,
    format_versions,
    get_format,
    latest_version,
)


__all__ = [
    "Cpp", "CppError",
    "FinitePrefix", "FinitePrefixError",
    "FormatError",
    "VersionedFormat",
    "card_number_syntax", "email_address",
    "format_names", "format_versions", "get_format", "latest_version",
]
