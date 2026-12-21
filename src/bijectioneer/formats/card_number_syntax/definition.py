from . import CARDINALITY, card_number_syntax

from bijectioneer.formats._support import FormatSpec
from bijectioneer.formats._versioning import VersionSpec


SPEC = FormatSpec(
    "card_number_syntax",
    "card_number_syntax",
    lambda: card_number_syntax,
    benchmark_count=10_000,
    cardinality=CARDINALITY,
)

VERSIONS = {1: VersionSpec(lambda: card_number_syntax)}
