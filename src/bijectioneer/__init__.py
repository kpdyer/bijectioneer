"""Exact, reversible ranking for formal languages.

Regex, UnambiguousCfg, and the catalog in bijectioneer.formats all
implement the Bijection protocol.
"""

from ._api import Bijection, RankError
from .cfg import UnambiguousCfg
from .regex import Regex


__version__ = "0.1.0"

__all__ = ["Bijection", "RankError", "Regex", "UnambiguousCfg"]
