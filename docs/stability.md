# Rank stability

A rank identifies a value only within one ordering. For `[ab]`, switching
the alphabet from `"ab"` to `"ba"` changes the string at rank zero from
`"a"` to `"b"` without changing which strings match.

## What to store

Keep the definition with each rank or in your schema.

| Source | What to keep |
| --- | --- |
| Catalog | Format name, explicit format version, and any parameters |
| `FinitePrefix` | Wrapped definition, exact cardinality, and any custom identity |
| `Regex` | Exact package version, pattern, and ordered alphabet |
| `UnambiguousCfg` | Exact package version, grammar text, and `max_weight` |
| Custom backend | Its version, configuration, and definition of canonical values |

Protocol peers must also agree on the value's representation, including
character encoding. Preserve the original data. Even a trailing newline
can change the rank.

## What stays stable

A [published catalog version](versioning.md) fixes membership, exact output,
and ordering across package releases. A fix that shifts ranks requires a
new format version. The old one stays available. The same pin and prefix
size give the same default `FinitePrefix` fingerprint.

Package and format versions are independent. During 0.x, minor releases may
change the Python API or how Bijectioneer interprets custom definitions.
Check the [changelog](../CHANGELOG.md) and your own known ranks before
upgrading. Pin the format version for ranks that outlive the process.
Direct constructors, presets, and `get_format()` without a version can
select a newer ordering.

## Limits

Private modules, cache files, timing, and `repr()` output can change.
A fingerprint alone can't reconstruct a mapping. Keep its definition.

Generated values follow each format's documented syntax. Validate and
handle them as usual before external use. See
[SECURITY.md](../SECURITY.md) for reporting and resource limits.
