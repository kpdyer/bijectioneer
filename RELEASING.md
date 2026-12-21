# Releasing

## One-time setup

- Before going public, check the full history, author and committer emails,
  branches, issues, pull requests, and workflow logs for private information.
  Run the secret scan, resolve any findings, and confirm the MIT license
  and attribution.
- Once the repository is public, enable
  [private vulnerability reporting](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)
  and verify the contact route in [SECURITY.md](SECURITY.md).
- Confirm the PyPI project name. Configure a trusted publisher for
  `kpdyer/bijectioneer`, workflow `publish.yml`, and GitHub environment
  `pypi`. Restrict that environment to release tags and review who can publish.

## Prepare a release

1. Set the same version in `pyproject.toml` and `src/bijectioneer/__init__.py`.
   Update [the changelog](CHANGELOG.md) with the release date and changes.
   Never reuse a published version.
2. Follow the [development setup](CONTRIBUTING.md#development-setup).
   Run these checks with an empty `dist/` directory.

   ```bash
   python -m ruff check .
   python -m mypy src/bijectioneer
   python -m unittest discover -s tests -v
   python -m build
   python -m twine check --strict dist/*
   ```

3. Inspect both archives. Check for the license, type marker, and C++ grammar.
   Confirm the source archive includes the guides, examples, and tests.
   Exclude caches and local artifacts.
4. Confirm CI passes on the release commit. CI runs Python 3.10 through 3.14
   and tests the installed wheel outside the checkout against the source
   archive, first with only the core package and then with the `fte` extra.
   Review the live libfte round trips and the security workflow.
5. Review the [format stability contract](docs/stability.md). From the
   second release onward, CI compares frozen vectors with the latest merged
   `vX.Y.Z` tag other than the current release. Verify the expected tag was
   checked. Keep all published formats constructible and give any new
   ordering a new format version.

## Publish

1. Create and push a signed `vX.Y.Z` tag for the tested commit. Use the
   matching changelog section for the GitHub release.
2. Publishing the GitHub release starts the PyPI upload workflow. It reruns
   CI, checks the tag against the installed wheel and module versions, and
   uploads the tested artifacts.
3. Verify the PyPI metadata, README, wheel, and source archive. In a fresh
   environment, install the published version and run the
   [quickstart](examples/quickstart.py). Install the `fte` extra and run
   [the live example](examples/fte_formats.py).
