# Changelog

All notable changes to `baysoz-otlpmetricgate` are documented in this file.

This project follows Semantic Versioning.

## [0.1.0] - 2026-12-20

### Added
- Initial release by **Baysöz Labs** (`baysozlabs@proton.me`).
- Offline OTLP metrics JSON conformance engine with rule IDs `MC001`-`MC022`.
- CLI commands: `scan` and `rules`.
- Output formats: text, JSON, SARIF 2.1.0.
- CI gate controls via `--fail-on error|warning|never`.
- Deterministic finding ordering and evidence payloads.
- Test suite for engine and CLI.
- Documentation: market research, architecture, security policy, plan, README.
- GitHub Actions CI with pytest, ruff, and semgrep.

[0.1.0]: https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate/releases/tag/v0.1.0
