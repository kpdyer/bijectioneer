"""Generate C++ programs and recover their ranks."""

from bijectioneer.formats import Cpp


def main() -> None:
    cpp = Cpp()
    for index in (0, 42, 250000):
        source = cpp.unrank(index)
        assert source.startswith("#include <iostream>\n")
        assert "int main()" in source
        assert cpp.rank(source) == index
        print(f"rank {index:>7}: {len(source)} source characters")

    for index, construct in (
        (702, "std::cout"),
        (60186, "data.push_back"),
        (549950, "ratio = 0.1"),
        (17878658, "for ("),
        (21355866, "while ("),
        (328672580, "if ("),
        (14594073439866, "} else {"),
        (159584824, "? 1 : 2"),
    ):
        source = cpp.unrank(index)
        assert construct in source
        assert cpp.rank(source) == index
        print(f"rank {index:>14}: {construct}")

    preview = "\n".join(cpp.unrank(42).splitlines()[:10])
    print("\nC++ preview:\n", preview, sep="")


if __name__ == "__main__":
    main()
