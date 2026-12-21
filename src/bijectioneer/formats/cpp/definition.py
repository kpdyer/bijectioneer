from . import Cpp

from bijectioneer.formats._support import FormatSpec
from bijectioneer.formats._versioning import VersionSpec


SPEC = FormatSpec("cpp", "Cpp()", Cpp, benchmark_count=100)

VERSIONS = {1: VersionSpec(Cpp, vector_prefix_count=100)}
