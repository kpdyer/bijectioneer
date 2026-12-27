# Using Bijectioneer with libfte

Bijectioneer ranks the strings in a language.
[libfte](https://github.com/kpdyer/libfte) encrypts and decrypts one value
at a time. Install the optional [`fte`](https://pypi.org/project/fte/)
extra for libfte 0.4.x.

```bash
python -m pip install 'bijectioneer[fte]'
```

Run the snippets below or download the
[complete example](../examples/fte_formats.py). The core library can rank
and unrank values without libfte.

## Encrypt bytes into structured text

By default, libfte authenticates byte messages. The encrypted frame's rank
selects a string from the output format. With libfte 0.4, the first
`2**512` C++ programs can carry up to 35 bytes of plaintext.

```python
import os
import fte
from bijectioneer.formats import FinitePrefix, get_format

programs = FinitePrefix(get_format("cpp", version=1), cardinality=2**512)
cipher = fte.FTE(output_format=programs, key=os.urandom(32))

message = b"hello from libfte"
assert len(message) <= cipher.max_plaintext_bytes
source = cipher.encrypt(message)
assert source.startswith("#include ")
assert cipher.decrypt(source) == message
```

Preserve every character and don't run the generated program. The output
matches the grammar and varies in length. For fixed-width output, see the
[fteproxy integration notes](fteproxy.md).

Check `max_plaintext_bytes` before encrypting. Even the full card format
can't hold an empty authenticated message. The
[libfte API](https://github.com/kpdyer/libfte/blob/master/docs/api.md)
explains frame overhead and plaintext limits.

## Use a finite regex directly

For authenticated messages, libfte reads `Regex.cardinality` directly.
This pattern produces 128 lowercase ASCII letters.

```python
import os
import fte
from bijectioneer import Regex

words = Regex("[a-z]{128}")
assert words.cardinality == 26**128
cipher = fte.FTE(output_format=words, key=os.urandom(32))
text = cipher.encrypt(b"hello")
assert len(text) == 128
assert cipher.decrypt(text) == b"hello"
```

Keep the package version, pattern, and ordered alphabet identical at both
ends. Use `FinitePrefix` if you need a smaller domain or a fingerprint for FF1.

## Define a finite domain

`FinitePrefix` preserves ranks zero through `cardinality - 1`. The first
trillion card ranks cover exactly the 13-digit Visa profile.

```python
from bijectioneer.formats import FinitePrefix, get_format

cards = FinitePrefix(get_format("card_number_syntax", version=1), cardinality=10**12)
assert cards.unrank(42) == "4000000000042"
assert cards.rank("4000000000042") == 42
assert cards.unrank(cards.cardinality - 1) == "4999999999999"
assert isinstance(cards.fingerprint, bytes)
```

The prefix can't exceed a declared finite size. For a custom grammar, use
`grammar.count_up_to(max_weight=...)` to size it. For other backends without
a declared size, check that the last rank exists.

Both peers need the same format, [version](versioning.md), and cardinality.
The default fingerprint combines the pinned format's public identity with
its size. For a custom bijection without an identity, pass nonempty bytes
as `identity`. Change them if the ordering or its meaning changes.

## Preserve a format with FF1

FF1 requires two finite formats with fingerprints and at least one million
input values. To keep the ciphertext in the same format as the plaintext,
use the same prefix for both.

```python
import os
import fte
from bijectioneer.formats import FinitePrefix, get_format

cards = FinitePrefix(get_format("card_number_syntax", version=1), cardinality=10**12)
cipher = fte.FTE(
    input_format=cards, output_format=cards, cipher="ff1", key=os.urandom(16)
)
plaintext = "4111111111111"
protected = cipher.encrypt(plaintext, tweak=b"cards.number")
assert len(protected) == 13 and protected.startswith("4")
assert cipher.decrypt(protected, tweak=b"cards.number") == plaintext
```

If a prefix spans multiple lengths or issuer prefixes, FF1 can change
either. The card format checks syntax and issuer prefixes only. It skips
Luhn and account validation.

## Map between formats with FF1

The output domain must be at least as large as the input domain. Here the
output is the first ten trillion addresses in the email profile.

```python
import os
import fte
from bijectioneer.formats import FinitePrefix, get_format

cards = FinitePrefix(get_format("card_number_syntax", version=1), cardinality=10**12)
addresses = FinitePrefix(get_format("email_address", version=1), cardinality=10**13)
cipher = fte.FTE(
    input_format=cards, output_format=addresses, cipher="ff1", key=os.urandom(16)
)
plaintext = "4111111111111"
address = cipher.encrypt(plaintext, tweak=b"export-token")
assert "@" in address
assert cipher.decrypt(address, tweak=b"export-token") == plaintext
```

Never send mail to generated addresses. If the output domain is larger,
some outputs have no corresponding input.

## Security and compatibility

These examples generate fresh keys on each run. Use separate keys for the
two modes. To decrypt, reuse the same key and configuration, including
the FF1 tweak.

FF1 is deterministic and unauthenticated. The same input, key, and tweak
produce the same output, and edits can go undetected. In the default
authenticated mode, the rank reveals the message length. See the
[libfte security model](https://github.com/kpdyer/libfte/blob/master/SECURITY.md).

The [dependency-free tests](../tests/test_fte_compatibility.py) check
fingerprints, sample ranks, and the first excluded value and index for all
three pinned million-value prefixes. The [live tests](../tests/test_fte_integration.py)
check FF1 outputs and round trips, authenticated messages between independent
providers, and capacity errors.
