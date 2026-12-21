from bijectioneer.formats import _support
from bijectioneer.formats.card_number_syntax.definition import SPEC


if __name__ == "__main__":
    _support.benchmark(SPEC)
