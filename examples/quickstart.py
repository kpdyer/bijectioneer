"""Count short strings of balanced parentheses and jump to rank 10**12."""

from bijectioneer import UnambiguousCfg


def main() -> None:
    pairs = UnambiguousCfg('s : "" | "(" s ")" s')
    count = pairs.count_up_to(max_weight=4)
    short = [pairs.unrank(i) for i in range(count)]
    assert short == ["", "()", "()()", "(())"]
    print("Balanced strings up to four characters", short)

    index = 10**12
    value = pairs.unrank(index)
    assert len(value) == 48
    assert pairs.rank(value) == index
    print(f"Rank {index:,} gives {value}")


if __name__ == "__main__":
    main()
