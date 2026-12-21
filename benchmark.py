"""Benchmark construction, ranking and unranking for Regex and UnambiguousCfg."""

from __future__ import annotations

import platform
import statistics
import sys
import timeit
from collections.abc import Callable

from bijectioneer import Bijection, Regex, UnambiguousCfg


SAMPLE_INDICES = (
    0, 1, 2, 3, 4, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377, 610, 987,
    1597, 2584, 4181, 6765, 10946, 17711, 28657, 46368, 75025, 121393,
    196418, 317811, 514229, 832040, 1346269, 2178309, 3524578, 5192227,
)
REPEATS = 9
BATCHES = 10
USERNAME_PATTERN = r"[a-z][a-z0-9]{2,15}"
EXPRESSION_GRAMMAR = '''
expr : term | term "+" expr
term : "x" | "y" | "(" expr ")"
'''


def _format_duration(seconds: float) -> str:
    if seconds < 0.001:
        return f"{seconds * 1000000:,.1f} us"
    return f"{seconds * 1000:,.2f} ms"


def _measure(
    label: str, operation: Callable[[], object], number: int, batch_size: int = 1
) -> None:
    totals = timeit.repeat(operation, repeat=REPEATS, number=number)
    samples = [total / number / batch_size for total in totals]
    median = statistics.median(samples)
    spread = f"{_format_duration(min(samples))}..{_format_duration(max(samples))}"
    print(
        f"{label:<24} {_format_duration(median):>10} median  "
        f"[{spread}]  {1 / median:>10,.0f} ops/s"
    )


def _benchmark_language(name: str, create: Callable[[], Bijection[str]]) -> None:
    print()
    _measure(f"{name}() construction", create, 20)
    language = create()
    values = tuple(language.unrank(index) for index in SAMPLE_INDICES)
    for index, value in zip(SAMPLE_INDICES, values, strict=True):
        assert language.rank(value) == index

    def rank_batch() -> None:
        for value in values:
            language.rank(value)

    def unrank_batch() -> None:
        for index in SAMPLE_INDICES:
            language.unrank(index)

    _measure(f"{name} rank()", rank_batch, BATCHES, len(values))
    _measure(f"{name} unrank()", unrank_batch, BATCHES, len(values))


def main() -> None:
    print("Bijectioneer benchmark")
    print(f"Python {platform.python_version()} | {platform.system()} {platform.machine()}")
    print(
        f"Median of {REPEATS} runs over {len(SAMPLE_INDICES)} warmed values "
        f"at ranks {SAMPLE_INDICES[0]:,}..{SAMPLE_INDICES[-1]:,}."
    )
    _benchmark_language("Regex", lambda: Regex(USERNAME_PATTERN))
    _benchmark_language("UnambiguousCfg", lambda: UnambiguousCfg(EXPRESSION_GRAMMAR))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
