"""Shared tests and benchmarks for catalog formats."""

from __future__ import annotations

import argparse
import gc
import hashlib
import platform
import statistics
import time
import unittest
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class FormatSpec:
    """One representative format configuration used by tests and benchmarks."""

    directory: str
    display_name: str
    factory: Callable[[], Any]
    benchmark_count: int = 10_000
    cardinality: int | None = None

    def __post_init__(self) -> None:
        if type(self.benchmark_count) is not int or self.benchmark_count <= 0:
            raise ValueError("benchmark_count must be a positive integer")
        if self.cardinality is not None and (
            type(self.cardinality) is not int or self.cardinality <= 0
        ):
            raise ValueError("cardinality must be a positive integer or None")


class FormatFunctionalTests(unittest.TestCase):
    """Check that each format can recover its ranks."""

    spec: FormatSpec

    def test_rank_and_unrank_round_trip(self) -> None:
        fmt = self.spec.factory()
        indices = [0, 1, 42, 1_000_000]
        size = self.spec.cardinality
        if size is not None:
            indices = [i for i in indices if i < size - 1]
            indices.append(size - 1)
        for index in indices:
            with self.subTest(format=self.spec.display_name, index=index):
                value = fmt.unrank(index)
                self.assertEqual(fmt.rank(value), index)


def _indices(
    count: int,
    max_index_bits: int,
    *,
    max_index: int | None = None,
) -> list[int]:
    """Build deterministic indices through the bit or finite-domain ceiling."""
    if count == 1:
        return [0]

    if max_index is not None:
        ceiling = min(max_index, (1 << max_index_bits) - 1)
        return [position * ceiling // (count - 1) for position in range(count)]

    indices = [0]
    for position in range(1, count):
        bit_length = max(
            1,
            (position * max_index_bits + count - 2) // (count - 1),
        )
        byte_length = (bit_length + 7) // 8
        value = int.from_bytes(
            hashlib.shake_256(position.to_bytes(8, "big")).digest(byte_length),
            "big",
        )
        value &= (1 << bit_length) - 1
        value |= 1 << (bit_length - 1)
        indices.append(value)
    return indices


def _timed(
    operation: Callable[[Any], Any],
    values: Sequence[Any],
    chunk_size: int,
) -> tuple[list[Any], float, list[float]]:
    outputs: list[Any] = []
    chunks: list[float] = []
    total_start = time.perf_counter_ns()
    for offset in range(0, len(values), chunk_size):
        chunk = values[offset : offset + chunk_size]
        start = time.perf_counter_ns()
        outputs.extend(operation(value) for value in chunk)
        elapsed = (time.perf_counter_ns() - start) / 1e9
        chunks.append(elapsed / len(chunk))
    return outputs, (time.perf_counter_ns() - total_start) / 1e9, chunks


def _coefficient_of_variation(samples: Sequence[float]) -> float:
    if len(samples) < 2:
        return 0.0
    return statistics.pstdev(samples) / statistics.fmean(samples)


def benchmark(spec: FormatSpec, argv: Sequence[str] | None = None) -> None:
    """Time rank() and unrank() for one format."""
    parser = argparse.ArgumentParser(
        description=f"Benchmark rank() and unrank() for {spec.display_name}."
    )
    parser.add_argument("--count", type=int, default=spec.benchmark_count)
    parser.add_argument("--max-index-bits", type=int, default=64)
    parser.add_argument(
        "--chunk-size",
        type=int,
        help="values per timing chunk (default: about 10 chunks, capped at 1000)",
    )
    arguments = parser.parse_args(argv)
    if arguments.count <= 0:
        parser.error("--count must be positive")
    if arguments.max_index_bits <= 0:
        parser.error("--max-index-bits must be positive")
    if arguments.chunk_size is not None and arguments.chunk_size <= 0:
        parser.error("--chunk-size must be positive")
    if spec.cardinality is not None and arguments.count > spec.cardinality:
        parser.error(
            f"--count cannot exceed this format's {spec.cardinality:,} values"
        )
    chunk_size = arguments.chunk_size or min(1_000, (arguments.count + 9) // 10)

    fmt = spec.factory()
    indices = _indices(
        arguments.count,
        arguments.max_index_bits,
        max_index=None if spec.cardinality is None else spec.cardinality - 1,
    )
    warm_count = min(100, len(indices))
    if warm_count == len(indices):
        warm_indices = indices
    else:
        warm_indices = [
            indices[position * (len(indices) - 1) // (warm_count - 1)]
            for position in range(warm_count)
        ]
    warm_values = [fmt.unrank(index) for index in warm_indices]
    if [fmt.rank(value) for value in warm_values] != warm_indices:
        raise RuntimeError(f"{spec.display_name} failed benchmark warmup")
    gc.collect()

    values, unrank_seconds, unrank_chunks = _timed(
        fmt.unrank, indices, chunk_size
    )
    gc.collect()
    recovered, rank_seconds, rank_chunks = _timed(
        fmt.rank, values, chunk_size
    )
    if recovered != indices:
        mismatch = next(
            index
            for index, (actual, expected) in enumerate(zip(recovered, indices))
            if actual != expected
        )
        raise RuntimeError(
            f"{spec.display_name} failed benchmark round trip at value {mismatch}"
        )
    average_size = statistics.fmean(map(len, values))
    actual_max_bits = max(index.bit_length() for index in indices)

    print(f"# {spec.display_name} rank/unrank benchmark")
    print()
    print(
        f"Python {platform.python_version()} · {platform.system()} "
        f"{platform.machine()} · {arguments.count:,} values · "
        f"indices up to {actual_max_bits} bits · "
        f"chunks of {chunk_size:,}"
    )
    print()
    print(
        "| Format | Values | Rank | Unrank | Avg. size | Rank CV | Unrank CV |"
    )
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    print(
        f"| `{spec.display_name}` | {arguments.count:,} | "
        f"{arguments.count / rank_seconds:,.1f} ops/s | "
        f"{arguments.count / unrank_seconds:,.1f} ops/s | "
        f"{average_size:,.1f} | "
        f"{_coefficient_of_variation(rank_chunks):.3f} | "
        f"{_coefficient_of_variation(unrank_chunks):.3f} |"
    )
