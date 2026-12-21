"""Shared errors for format packages."""

from bijectioneer import RankError


class FormatError(RankError):
    """A value or index falls outside the format."""
