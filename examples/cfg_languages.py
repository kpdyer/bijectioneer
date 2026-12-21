#!/usr/bin/env python3
"""Rank arithmetic expressions and C++ programs with context-free grammars."""

from bijectioneer import UnambiguousCfg
from bijectioneer.formats import Cpp


expressions = UnambiguousCfg("""
    expr : term | term "+" expr
    term : "x" | "y" | "(" expr ")"
""")

expression = expressions.unrank(42)
assert expressions.rank(expression) == 42
print("arithmetic expression:", expression)

cpp = Cpp()
source = cpp.unrank(42)
assert cpp.rank(source) == 42
print("C++ program:", source.splitlines()[-2].strip())
