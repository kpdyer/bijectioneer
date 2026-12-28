# Using Bijectioneer with fteproxy

Bijectioneer works with [libfte](fte.md). fteproxy also needs a fixed
record width to read a byte stream. The number of ranks alone can't tell
it how many bytes to read.

- [fteproxy 0.4.0 on PyPI](https://pypi.org/pypi/fteproxy/0.4.0/json) requires
  `fte<0.5.0,>=0.4.0`, so it can share an environment with Bijectioneer's
  `fte` extra. Earlier releases (`0.3.2` and older) require `fte>=0.3.0,<0.4`
  and cannot share an environment with Bijectioneer.
- [fteproxy's implementation](https://github.com/kpdyer/fteproxy/blob/main/fteproxy/__init__.py)
  uses libfte 0.4. Its socket interface takes a regex and a byte length, then
  constructs `fte.RegexFormat` internally. The
  [record decoder](https://github.com/kpdyer/fteproxy/blob/main/fteproxy/record_layer.py)
  reads exactly `cipher.output_format.max_length` bytes for the formatted part
  of each record.

## Check a fixed-width provider

Both providers below enumerate the same 128-character lowercase hexadecimal
strings in the same order. The adapter gives libfte the exact capacity and
encodes each character as one ASCII byte.

```python
import os
import fte
from bijectioneer import Regex

class Hex128:
    min_length = max_length = 128
    words = Regex(r"[0-9a-f]{128}", alphabet="0123456789abcdef")
    cardinality = words.cardinality

    def rank(self, value: bytes, /) -> int:
        return self.words.rank(value.decode("ascii"))

    def unrank(self, index: int, /) -> bytes:
        return self.words.unrank(index).encode("ascii")

provider = Hex128()
reference = fte.RegexFormat(r"^[0-9a-f]+$", length=128)
assert provider.cardinality == reference.cardinality == 16**128
key = os.urandom(32)
custom = fte.FTE(output_format=provider, key=key)
builtin = fte.FTE(output_format=reference, key=key)
assert custom.max_plaintext_bytes == builtin.max_plaintext_bytes == 35

for message in (b"", b"example", bytes(range(35))):
    record = custom.encrypt(message)
    assert len(record) == 128
    assert builtin.decrypt(record) == message
    assert custom.decrypt(builtin.encrypt(message)) == message
```

This tests authenticated messages in both directions without opening a
proxy connection. The ranks agree for this alphabet, encoding, and length.
Regex dialects may interpret the same pattern differently. FF1 also uses
format fingerprints.

## Remaining work in fteproxy

1. Let each direction accept a fixed-width bytes provider alongside the
   existing regex configuration. Both endpoints must agree on the ordering,
   encoding, and byte width. Keep stream framing in fteproxy.
2. Check capacity when configuring the connection. In the 0.4 record layer,
   format mode reserves 12 plaintext bytes for length and sequence number,
   leaving 23 payload bytes in this example. Hybrid mode also needs a
   four-byte body length in its formatted header.
3. Test both directions with split reads, multiple records in one read,
   and mismatched configurations before advertising proxy support.

The email and C++ formats need different framing or a subset with a fixed
byte width. A rank prefix alone can't guarantee that width. Padding or
trimming a value can change its rank.
