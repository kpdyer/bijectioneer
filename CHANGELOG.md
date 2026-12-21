# Changelog

## 0.1.0 (2026-12-21)

First public release.

- Rank and unrank whole strings with `Regex` and `UnambiguousCfg`, or implement
  `rank()` and `unrank()` for a custom `Bijection`.
- Get exact finite sizes from `Regex.cardinality` and count strings through
  a chosen grammar weight with `UnambiguousCfg.count_up_to()`.
- Pin version 1 of `email_address`, `card_number_syntax`, and `cpp`
  with `get_format()`. The [stability contract](docs/stability.md) explains
  what to store with a rank.
- Define finite domains with `FinitePrefix`. The `fte` extra adds libfte
  0.4.x for authenticated byte messages and deterministic FF1 examples.
- Reuse C++ counting tables across processes with an optional local cache.
