# Security policy

## Supported versions

Security fixes target the latest public release. Before the first release,
report issues against the current main branch.

## Reporting a vulnerability

Report suspected vulnerabilities privately through
[`kpdyer/bijectioneer`](https://github.com/kpdyer/bijectioneer/security/advisories/new) on GitHub.
If private reporting is unavailable, use the contact information on the
owner's GitHub profile. Don't open a public issue.

Include the affected version, backend, minimal reproducer, impact, and any
suggested mitigation. Expect an acknowledgement within seven days.

## Scope

A rank is reversible without a key. Never use it to hide data or as a
source of randomness. Report issues in the encryption layer through
[libfte's security process](https://github.com/kpdyer/libfte/blob/master/SECURITY.md).

Treat regexes and grammar definitions as trusted configuration. Bound input
lengths and rank sizes before processing untrusted data. Compiler limits and
grammar weights don't impose a general CPU or memory budget. Use a private
cache directory for C++ counting tables. The cache checksum detects
accidental corruption only.

Treat generated values like untrusted user input. Apply the same escaping,
authorization, network, rendering, compiler, and execution controls.

Report resource exhaustion if a small, documented input bypasses a limit
or requires substantially more work than the backend's stated complexity
predicts. Reaching a documented limit alone is expected. For example,
`Regex` raises `RegexComplexityError` for oversized patterns and
`UnambiguousCfg` stops at `max_weight`.
