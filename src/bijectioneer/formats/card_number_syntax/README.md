# `card_number_syntax`

`card_number_syntax` ranks strings of 13 to 16 ASCII digits by length,
then by numeric value. It checks only the issuer prefix and length.

## Use it

The singleton maps each accepted string to one rank. `unrank()` returns
the exact string at that rank.

```python
from bijectioneer.formats.card_number_syntax import CARDINALITY, card_number_syntax

assert card_number_syntax.rank("4000000000042") == 42
assert card_number_syntax.unrank(42) == "4000000000042"
assert card_number_syntax.cardinality == CARDINALITY
assert card_number_syntax.unrank(CARDINALITY - 1) == "6599999999999999"
```

`rank()` takes a string. `unrank()` takes a non-negative `int` and rejects
`bool`. Invalid strings and indices at or above `CARDINALITY` raise
`FormatError`, a subclass of `RankError`. If you store ranks, pin the
ordering with `get_format("card_number_syntax", version=1)`.

## Exact language and ordering

| Brand | Leading digits | Length |
| --- | --- | ---: |
| Visa | `4` | 13 or 16 |
| Mastercard | `51`–`55`, `2221`–`2720` | 16 |
| American Express | `34`, `37` | 15 |
| Diners Club | `300`–`305`, `36`, `38` | 14 |
| Discover | `6011`, `65` | 16 |
| JCB | `2131`, `1800` | 15 |
| JCB | `35` | 16 |

These ranges also appear in Jan Goyvaerts’s
[guide to card number formats](https://www.regular-expressions.info/creditcard.html).
Version 1 fixes them as written above.

The implementation groups prefixes by total length and prefix width, then
fills the remaining positions with digits. For example, the 16-digit range
from `2221` through `2720` splits into `2221`–`2229`, `223`–`229`, `23`–`26`,
`270`–`271`, and `2720`. A three-digit prefix leaves 13 digits to fill.

The alternatives don't overlap. Together they match 2,224,800,000,000,000
strings (about 2⁵¹), with ranks from 0 through 2,224,799,999,999,999.
Shortlex order skips all other strings. Within a length, the prefix
determines brand order. For example, 16-digit Mastercard numbers starting
with `2` come before Visa numbers, and those starting with `5` come after.

| First rank | Length | Members | Brands in order |
| ---: | ---: | ---: | --- |
| 0 | 13 | 10¹² | Visa |
| 10¹² | 14 | 2.6 × 10¹² | Diners Club |
| 3.6 × 10¹² | 15 | 2.02 × 10¹³ | JCB `1800` and `2131`, then American Express |
| 2.38 × 10¹³ | 16 | 2.201 × 10¹⁵ | Mastercard `2221`–`2720`, JCB `35`, Visa, Mastercard `51`–`55`, Discover |

## Example outputs

The unit tests check these rank and number pairs.

| Rank | Number |
| ---: | --- |
| 0 | `4000000000000` |
| 1,000,000 | `4000001000000` |
| 111,111,111,111 | `4111111111111` |
| 999,999,999,999 | `4999999999999` |
| 10¹² | `30000000000000` |
| 1,569,309,025,904 | `30569309025904` |
| 3,599,999,999,999 | `38999999999999` |
| 3,600,000,000,000 | `180000000000000` |
| 22,082,246,310,005 | `378282246310005` |
| 10¹⁴ | `2297200000000000` |
| 734,911,111,111,111 | `4111111111111111` |
| 10¹⁵ | `4376200000000000` |
| 2,023,800,000,000,004 | `5500000000000004` |
| 2,123,911,111,111,117 | `6011111111111117` |
| 2,224,799,999,999,999 | `6599999999999999` |

## Limits

The format never normalizes input. It rejects the empty string, non-ASCII
digits, hyphens, and spaces (as in `4111 1111 1111 1111`). Even a familiar
prefix can fail at the wrong length, as in `41111111111111111`,
`411111111111`, or `3000000000000000`. Unsupported prefixes include those
in `1234567890123456`, `5600000000000000`, `2220000000000000`,
`2721000000000000`, and `6012000000000000`.

The format skips the Luhn check, so it accepts `4111111111111111` and
all nine other choices for its last digit. It doesn't track changes to
issuer ranges, distinguish debit from credit, or verify issuance or
account validity.

Never submit generated numbers to payment systems. Anyone can reverse
a rank, so apply your payment environment's controls to real card numbers.

## Test and benchmark

Run all tests for this format from the repository root.

```console
PYTHONPATH=src python3 -m unittest discover \
  -s src/bijectioneer/formats/card_number_syntax -p 'test_functional.py' -v
```

For a quick benchmark, use 10 values.

```console
PYTHONPATH=src python3 -m bijectioneer.formats.card_number_syntax.benchmark \
  --count 10 --max-index-bits 16 --chunk-size 5
```

The default run spaces 10,000 ranks evenly across the full range.

```console
PYTHONPATH=src python3 -m bijectioneer.formats.card_number_syntax.benchmark
```

The benchmark uses deterministic ranks, times `rank()` and `unrank()`
separately, and checks each round trip. It reports rates, average number
length, and timing variation across chunks. Rates depend on the machine
and Python build.
