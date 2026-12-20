# Plan — baysoz-otlpmetricgate

**Baysöz Labs** (`baysozlabs@proton.me`)

## Goal

Ship a production-grade, offline OTLP metrics JSON conformance oracle with deterministic CI gates.

## Delivered (v0.1.0)

- [x] Market research and gap analysis (`docs/MARKET_RESEARCH.md`)
- [x] Architecture spec (`docs/ARCHITECTURE.md`)
- [x] Python 3.13+ package with zero runtime dependencies
- [x] Rule engine with stable IDs `MC001`-`MC022`
- [x] CLI: `scan` (text/json/sarif), `rules`, `--version`, `--fail-on`, `--max-findings`
- [x] SARIF 2.1.0 output for CI/code scanning
- [x] Tests covering valid payloads, counter resets, histogram corruption, duplicates, temporality conflicts, gauge misuse, invalid shapes, CLI formats
- [x] Quality gates: pytest, ruff (E,F,W,S,B), semgrep (p/default)
- [x] CI workflow, docs, MIT license, Baysöz Labs attribution

## Next increments

- [ ] OTLP protobuf input support (optional dependency)
- [ ] Configurable rule suppressions/baseline file
- [ ] JSON Schema-assisted structural diagnostics
- [ ] More semantic-convention-aware checks (unit/name/type compatibility)
- [ ] Stream/NDJSON input for batch CI scans
- [ ] GitHub Action wrapper
