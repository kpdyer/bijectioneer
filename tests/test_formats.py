"""Include the colocated format suites in the default test command."""

from importlib import import_module

from bijectioneer.formats import format_names


def load_tests(loader, suite, _pattern):
    for name in format_names():
        module = import_module(f"bijectioneer.formats.{name}.test_functional")
        suite.addTests(loader.loadTestsFromModule(module))
    return suite
