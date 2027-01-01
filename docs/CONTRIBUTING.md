# Development and release procedure

[Manual index](../README.md#manuals) · [Architecture](ARCHITECTURE.md)

Use a fresh virtual environment. The [Mac constraints](../constraints-macos-py314.txt) capture runtime and MCP packages on the tested Python 3.14 Mac. Use them with pip’s -c option on a compatible host. For other platforms allow the package ranges to resolve compatible wheels.

```sh
python -m pip install ".[mcp]" build scikit-image ruff==0.17.8 mypy==2.5.0
python -m pip check
ruff format --check photorestoration tests
ruff check photorestoration tests
python -m mypy
python -m unittest discover -s tests -v
python -m tests.regression --baseline tests/reference.json
python -m build
```

Static type checks cover the scheduling, quality and tile modules. Portable CI also builds on Linux, Windows and macOS. To exercise real models, use the explicit workflow dispatch option after reviewing the download terms. Check installed artifacts with `photo-restore models --verify` and the exact installed keys.

Use synthetic or rights-cleared fixtures. Preserve one high-quality JPEG, never overwrite an existing path, and never let retries bypass a hold. Include regression cases for new behavior. Keep personal identifiers and absolute local paths out of fixtures and release notes.

For a release, update the package version, skill metadata, README, reference and changelog together. Run [quality gates](QUALITY_ASSURANCE.md). Build a wheel and source archive, test an isolated install and check SHA-256 digests. Tag the tested commit using vMAJOR.MINOR.PATCH. Publish matching artifacts and checksums, verify the GitHub asset digests, then check installed commands and skill discovery. Never replace an existing tag or artifact to hide a change.
