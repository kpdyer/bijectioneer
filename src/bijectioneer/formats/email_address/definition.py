from . import email_address

from bijectioneer.formats._support import FormatSpec
from bijectioneer.formats._versioning import VersionSpec


SPEC = FormatSpec(
    "email_address", "email_address", lambda: email_address, benchmark_count=1_000
)

VERSIONS = {1: VersionSpec(lambda: email_address)}
