# `email_address`

`email_address` ranks ASCII email addresses with a dot-atom local part and
a lowercase DNS domain. Every non-negative integer maps to one address,
and every accepted address maps back to one integer.

## Use it

Use the `email_address` singleton directly. Its language is infinite, so
`cardinality` is `None`.

```python
from bijectioneer.formats import email_address

assert email_address.cardinality is None
assert email_address.rank("a@b.cc") == 730
assert email_address.unrank(730) == "a@b.cc"
```

`rank()` takes a string and raises `FormatError` (a subclass of `RankError`)
for invalid addresses. `unrank()` takes a non-negative `int` and rejects
`bool`. If you store ranks, pin the ordering with
`get_format("email_address", version=1)`.

## Exact language and ordering

The format covers a subset of RFC 5322 `addr-spec`, including
`Alice.Smith+news@mail.example.co.uk`, `user+tag@sub.example.com`, and
`` !#$%&'*+-/=?^_`{|}~@x.io ``.

- Before `@`, single dots separate nonempty atoms. Each atom can contain
  ASCII letters, digits, and `` !#$%&'*+-/=?^_`{|}~ ``. Case matters.
- After `@`, one or more labels precede the top-level label. Each has
  1 to 63 lowercase letters, digits, or interior hyphens, followed by a dot.
- The top-level label has 2 to 63 lowercase letters.

```regex
[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}
```

Shortlex order puts shorter addresses first. For equal lengths,
`email_address` compares characters from left to right in this order,
skipping invalid addresses.

```text
abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ!#$%&'*+-/=?^_`{|}~.@
```

Lowercase letters come first to keep low ranks readable, followed by
digits, uppercase letters, and punctuation.

## Example outputs

The shortest addresses have six characters, as in `a@a.aa`. There are
81 choices for the local character, 36 for the first domain label, and
676 for the two-letter top-level label. These 81 × 36 × 676 = 1,971,216
addresses fill ranks 0 through 1,971,215. The top-level label changes
fastest, then the first domain label, then the local character.

The unit tests check these rank and address pairs.

| Rank | Address |
| ---: | --- |
| 0 | `a@a.aa` |
| 1 | `a@a.ab` |
| 25 | `a@a.az` |
| 26 | `a@a.ba` |
| 42 | `a@a.bq` |
| 676 | `a@b.aa` |
| 1,000 | `a@b.mm` |
| 576,627 | `x@y.zz` |
| 1,000,000 | `F@d.ho` |
| 1,971,215 | `~@9.zz` |
| 1,971,216 | `aa@a.aa` |
| 2³² | `l0u@f.xw` |
| 2⁶⁴ | `kPS=!Pst@q.qq` |
| 23,228,885,659,385,480,836,040 | `bob@example.org` |
| 81,749,691,019,611,555,221,059,232 | `alice@example.com` |

## Limits

`unrank(rank(value))` preserves every accepted address exactly. The format
doesn't trim whitespace or convert uppercase domain letters to lowercase.
It rejects the empty string, addresses without `@`, and these forms.

- Empty atoms (`.a@b.cc`, `a.@b.cc`, `a..b@b.cc`) and quoted local parts
  (`"a"@b.cc`).
- Domains without a dot (`a@localhost`), with a trailing dot, uppercase
  letters (`a@Example.com`), or empty labels (`a@b..cc`).
- Labels over 63 characters or with a leading or trailing hyphen, and
  invalid top-level labels (`a@b.c`, `a@b.c0m`).
- Domain literals (`a@[192.0.2.1]`), display names, comments, whitespace
  (including folding whitespace), and non-ASCII text such as RFC 6531
  internationalized addresses.

The format sets no limit on local-part length, label count, or total
length. It doesn't enforce the RFC 5321 limits of 64 octets for the local
part and 253 for the domain. Ranks and generated addresses can grow
arbitrarily large.

The format accepts undelegated top-level labels. It doesn't check whether
a domain resolves or a mailbox exists. Don't treat generated addresses
as contacts or assume you can send mail to them.

## Test and benchmark

Run all tests for this format from the repository root.

```console
PYTHONPATH=src python3 -m unittest discover \
  -s src/bijectioneer/formats/email_address -p 'test_functional.py' -v
```

For a quick benchmark, use 10 values.

```console
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark \
  --count 10 --max-index-bits 16 --chunk-size 5
```

The default run samples 1,000 ranks up to 64 bits long.

```console
PYTHONPATH=src python3 -m bijectioneer.formats.email_address.benchmark
```

The benchmark uses deterministic ranks, times `rank()` and `unrank()`
separately, and checks each round trip. It reports rates, average address
length, and timing variation across chunks. Rates depend on the machine
and Python build.
