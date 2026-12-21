"""Rank perfect squares by their integer roots."""

from math import isqrt

from bijectioneer import RankError


class SquareError(RankError):
    """The integer isn't a perfect square."""


class Squares:
    def rank(self, value: int) -> int:
        if type(value) is not int:
            raise TypeError("value must be an integer")
        if value < 0:
            raise SquareError("value must be non-negative")
        root = isqrt(value)
        if root * root != value:
            raise SquareError("value is not a perfect square")
        return root

    def unrank(self, index: int) -> int:
        if type(index) is not int:
            raise TypeError("index must be an integer")
        if index < 0:
            raise ValueError("index must be non-negative")
        return index * index


def main() -> None:
    squares = Squares()
    value = squares.unrank(12)
    assert value == 144
    assert squares.rank(value) == 12
    print("rank 12 in Squares is", value)


if __name__ == "__main__":
    main()
