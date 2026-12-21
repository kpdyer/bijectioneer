# Format versioning

Store the format name and explicit version with any rank you save or send.
A published version keeps the same ordering across package releases.
Changes to membership or ranks require a new version, and the old one stays
available. For custom languages, see the [stability contract](stability.md).

## Pin a version

`get_format()` returns a `VersionedFormat` pinned to one published ordering.
Omit `version` only if you want upgrades to select the latest version.

```python
from bijectioneer.formats import get_format, latest_version

programs = get_format("cpp", version=1)
addresses = get_format("email_address", version=1)
assert programs.rank(programs.unrank(42)) == 42
assert addresses.unrank(42) == "a@a.bq"
assert get_format("cpp").version == latest_version("cpp")
```

Each instance has `rank()`, `unrank()`, and read-only metadata.

```python
from bijectioneer.formats import get_format

cards = get_format("card_number_syntax", version=1)
assert cards.name == "card_number_syntax"
assert cards.version == 1
assert cards.parameters == {}
assert cards.identity == b"bijectioneer:format:card_number_syntax:v1"
```

No current format takes parameters. The public `identity` bytes identify
the ordering across releases. Two instances compare equal exactly when
their identities match.

You can't construct a `VersionedFormat` directly or give a custom language a
catalog version. For a custom `FinitePrefix`, choose unique `identity` bytes
for its ordering. Identities starting with `b"bijectioneer:format:"` are
reserved for the matching catalog pin and its prefixes.

## Discover published versions

```python
from bijectioneer.formats import format_names, format_versions, latest_version

assert format_names() == ("card_number_syntax", "cpp", "email_address")
assert format_versions("email_address") == (1,)
assert latest_version("email_address") == 1
```

## Use with libfte

`FinitePrefix` gives libfte a finite domain. Its fingerprint combines the
pinned format's identity and the exact prefix size.

```python
from bijectioneer.formats import FinitePrefix, get_format

cards = get_format("card_number_syntax", version=1)
prefix = FinitePrefix(cards, cardinality=10**12)
assert prefix.identity == cards.identity
assert prefix.rank(prefix.unrank(42)) == 42
```

Save or hard-code `("card_number_syntax", 1, {}, 10**12)` to rebuild this
domain in any future release. See the [FTE guide](fte.md) for encryption
examples.

## Check compatibility

Each format declares its versions in `definition.py`.
[The frozen vectors](../tests/data/format_version_vectors.json) record
sample values and a digest of the first ranks. They cover card length
boundaries and ranks up to `2**512 - 1` for email and C++.

Tests check the registry against these vectors in both directions. CI also
checks that all entries from the previous release remain unchanged.
Samples can catch regressions but can't prove every rank is stable.

## Publish an improved format version

1. Preserve the old definition and inputs. For example, copy the original
   grammar to `grammar_v1.g` and point the v1 factory at it before editing
   the default grammar.
2. Add the next version to `VERSIONS` in the format's `definition.py`.
   Update the default constructor or preset when appropriate.
3. Run the generator, which only adds vectors. Review the additions and
   add a fingerprint fixture to the
   [compatibility tests](../tests/test_fte_compatibility.py).

   ```bash
   PYTHONPATH=src python tests/generate_format_version_vectors.py
   ```

4. Run the full suite. Check how engine changes affect older definitions,
   including ranks outside the sample.
