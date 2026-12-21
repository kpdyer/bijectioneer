"""Versioned catalog registry.

A published format version fixes membership and rank order across package
releases. Each format package declares its versions in ``definition.py``.
Regression tests compare them with frozen examples in ``tests/data``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import import_module, resources
from threading import Lock
from typing import Any, Callable, final

from bijectioneer import Bijection


_CATALOG_PREFIX = b"bijectioneer:format:"


@dataclass(frozen=True, slots=True)
class VersionSpec:
    """One published, immutable ordering of a catalog format.

    ``factory`` builds the bijection from keyword arguments. Tests record a
    digest of up to ``vector_prefix_count`` leading ranks per configuration
    in ``vector_parameters``. By default, they call the factory once without
    arguments.
    """

    factory: Callable[..., Bijection[Any]]
    vector_parameters: tuple[dict[str, object], ...] = ({},)
    vector_prefix_count: int = 256

    def __post_init__(self) -> None:
        if not callable(self.factory):
            raise TypeError("factory must be callable")
        if not isinstance(self.vector_parameters, tuple) or not self.vector_parameters:
            raise TypeError("vector_parameters must be a non-empty tuple")
        for parameters in self.vector_parameters:
            if not isinstance(parameters, dict) or any(
                not isinstance(key, str) for key in parameters
            ):
                raise TypeError(
                    "each vector parameter set must be a dict with string keys"
                )
        if type(self.vector_prefix_count) is not int or self.vector_prefix_count <= 0:
            raise ValueError("vector_prefix_count must be a positive integer")


def format_identity(name: str, version: int, parameters: dict[str, object]) -> bytes:
    """Identify an ordering independently of the package release."""

    text = f"{name}:v{version}"
    if parameters:
        try:
            text += ":" + json.dumps(
                parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=True
            )
        except TypeError as error:
            raise TypeError(
                "format parameters must be JSON-serializable values"
            ) from error
    return _CATALOG_PREFIX + text.encode("utf-8")


@final
class VersionedFormat:
    """A catalog format pinned to one published, immutable ordering.

    ``get_format()`` wraps the format's ``rank()`` and ``unrank()`` methods
    and adds ``name``, ``version``, ``parameters``, and public ``identity`` bytes.
    Instances compare equal when their identities match.
    """

    __slots__ = ("_bijection", "_identity", "_name", "_parameters", "_version")

    _name: str
    _version: int
    _parameters: dict[str, object]
    _bijection: Bijection[Any]
    _identity: bytes

    def __init__(self) -> None:
        raise TypeError("Use get_format() to pin a catalog format")

    @property
    def name(self) -> str:
        """The catalog format name."""

        return self._name

    @property
    def version(self) -> int:
        """The pinned published version."""

        return self._version

    @property
    def parameters(self) -> dict[str, object]:
        """A copy of the format parameters."""

        return dict(self._parameters)

    @property
    def cardinality(self) -> int | None:
        """Exact finite size when the pinned format declares one, otherwise None."""

        return getattr(self._bijection, "cardinality", None)

    @property
    def identity(self) -> bytes:
        """Public ordering ID and default identity for ``FinitePrefix``."""

        return self._identity

    def rank(self, value: Any, /) -> int:
        """Return ``value``'s rank in the pinned ordering."""

        return self._bijection.rank(value)

    def unrank(self, index: int, /) -> Any:
        """Return the value at ``index`` in the pinned ordering."""

        return self._bijection.unrank(index)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, VersionedFormat):
            return NotImplemented
        return self._identity == other._identity

    def __hash__(self) -> int:
        return hash(self._identity)

    def __repr__(self) -> str:
        arguments = [f"{self._name!r}", f"version={self._version}"]
        arguments.extend(
            f"{key}={self._parameters[key]!r}" for key in sorted(self._parameters)
        )
        return f"get_format({', '.join(arguments)})"


_registry_lock = Lock()
_registry: dict[str, dict[int, VersionSpec]] | None = None


def _read_versions(name: str) -> dict[int, VersionSpec]:
    module = import_module(f"{__package__}.{name}.definition")
    versions = getattr(module, "VERSIONS", None)
    if not isinstance(versions, dict) or not versions:
        raise RuntimeError(
            f"format package {name!r} must declare a non-empty VERSIONS "
            "mapping in definition.py"
        )
    for version, spec in versions.items():
        if type(version) is not int or version < 1:
            raise RuntimeError(
                f"format package {name!r} declares invalid version {version!r}; "
                "versions are integers >= 1"
            )
        if not isinstance(spec, VersionSpec):
            raise RuntimeError(
                f"format package {name!r} version {version} "
                "must be declared with VersionSpec"
            )
    return dict(sorted(versions.items()))


def _load_registry() -> dict[str, dict[int, VersionSpec]]:
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                names = sorted(
                    entry.name
                    for entry in resources.files(__package__).iterdir()
                    if entry.is_dir()
                    and not entry.name.startswith("_")
                    and entry.joinpath("definition.py").is_file()
                )
                _registry = {name: _read_versions(name) for name in names}
    return _registry


def _require_known_name(name: str) -> dict[int, VersionSpec]:
    registry = _load_registry()
    if name not in registry:
        known = ", ".join(registry)
        raise ValueError(f"unknown format {name!r}; available formats: {known}")
    return registry[name]


def format_names() -> tuple[str, ...]:
    """Return every catalog format name, sorted."""

    return tuple(_load_registry())


def format_versions(name: str) -> tuple[int, ...]:
    """Return ``name``'s published versions in ascending order."""

    return tuple(_require_known_name(name))


def latest_version(name: str) -> int:
    """Return ``name``'s newest published version."""

    return max(_require_known_name(name))


def get_format(
    name: str, /, *, version: int | None = None, **parameters: Any
) -> VersionedFormat:
    """Return one published ordering of catalog format ``name``.

    The default is the latest version. For stored or shared ranks, pin
    the version explicitly, as in ``get_format("email_address", version=1)``.
    Keep the (name, version, parameters) tuple or the format's ``identity``
    bytes with each rank. Published orderings never change. No current
    format takes extra keyword arguments.
    """

    # Use the same string for lookup and identity, even for str-backed enums.
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    name = str.__str__(name)
    versions = _require_known_name(name)
    if version is None:
        version = max(versions)
    elif type(version) is not int:
        raise TypeError("version must be an integer")
    if version not in versions:
        published = ", ".join(str(number) for number in versions)
        raise ValueError(
            f"format {name!r} has no published version {version}; "
            f"published versions: {published}"
        )
    pinned = object.__new__(VersionedFormat)
    pinned._name = name
    pinned._version = version
    pinned._parameters = parameters
    pinned._bijection = versions[version].factory(**parameters)
    pinned._identity = format_identity(name, version, parameters)
    return pinned


def _vector_targets() -> tuple[tuple[str, int, dict[str, object], int], ...]:
    """Enumerate every (name, version, parameters, prefix_count) to freeze."""

    return tuple(
        (name, version, dict(parameters), spec.vector_prefix_count)
        for name, versions in _load_registry().items()
        for version, spec in versions.items()
        for parameters in spec.vector_parameters
    )


__all__ = [
    "VersionSpec",
    "VersionedFormat",
    "format_identity",
    "format_names",
    "format_versions",
    "get_format",
    "latest_version",
]
