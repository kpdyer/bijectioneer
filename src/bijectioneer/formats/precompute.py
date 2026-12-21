"""Precompute C++ counting tables for later processes.

Run ``python -m bijectioneer.formats.precompute`` once per machine or image
to load tables in milliseconds on first use. Otherwise, ``Cpp()`` computes
and saves them as needed. The cache honors ``BIJECTIONEER_CACHE_DIR`` and
``BIJECTIONEER_NO_CACHE``.
"""

from __future__ import annotations

import time


def main() -> None:
    from bijectioneer.formats.cpp import _grammar as cpp_grammar

    grammar = cpp_grammar()
    path = grammar._cache_path
    if path is None:
        print("cpp: cache disabled, nothing to do")
        return
    started = time.perf_counter()
    grammar._fill_to(grammar._persist_cap)
    if grammar._persisted < grammar._persist_cap:
        raise SystemExit(f"Could not write the C++ counting tables to {path}")
    elapsed = time.perf_counter() - started
    print(
        f"cpp: tables ready through weight {grammar._filled} "
        f"in {elapsed:.2f}s at {path}"
    )


if __name__ == "__main__":
    main()
