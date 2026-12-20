# Market Research — baysoz-otlpmetricgate

**Author:** Baysöz Labs (`baysozlabs@proton.me`)  
**Date:** 2026-12-20  
**Domain:** systems-observability / OpenTelemetry metrics quality gates

## Problem

OpenTelemetry (OTel) metrics are now the default interchange format across SDKs, collectors, gateways, and vendors. In practice, teams routinely ship OTLP metrics payloads that are structurally valid JSON but semantically broken:

- **Cumulative monotonic resets without semantic intent** (counter goes down) causing backend rate calculations and billing signals to corrupt silently.
- **Temporality drift** (same metric emitted as DELTA in one scope and CUMULATIVE in another) producing double-counting or dropped series after collector conversion.
- **Histogram shape corruption** (`bucketCounts` length != `explicitBounds+1`, count != sum of buckets, min/max impossible) which breaks quantile estimation and downstream rollups.
- **Duplicate metric identities** (same name/type/temporality in same resource+scope) leading to undefined merge behavior.
- **Invalid values** (NaN/Inf, negative monotonic sums, malformed timestamps) that some backends accept and others reject non-deterministically.
- **High-cardinality attributes** (user.id, request.id, trace_id on metrics) that explode time series cost in Prometheus-compatible backends.

These failures are often discovered only after data reaches a collector or SaaS backend. The debugging loop is slow: reproduce exporter output, inspect OTLP JSON, reason about the spec, then patch SDK instrumentation.

## Ecosystem scan (live signals)

### Existing Baysöz Labs portfolio (local)

`/home/runner/work/_temp/existing-repos.json` contains 100 existing Baysöz Labs projects. Relevant adjacent observability tools already exist:

- `baysoz-cardguard` — Prometheus/OpenMetrics cardinality/label-risk oracle
- `baysoz-metricpact` — Prometheus/OpenMetrics exposition contract-diff
- `baysoz-otelenv` — OTel environment-variable conformance/drift oracle
- `baysoz-semconvproof` — OTLP JSON trace/span semantic-convention conformance
- `baysoz-logcanon` — OTLP JSON log-record conformance oracle
- `baysoz-collectorcfg` — OTel Collector pipeline config conformance
- `baysoz-nathist` — native-histogram geometry/reset/quantile oracle
- `baysoz-samplerproof`, `baysoz-traceskew`, `baysoz-tracepath`, etc.

**Gap:** there is no offline OTLP *metrics data payload* conformance oracle. Existing repos cover config, logs, traces, Prometheus exposition, and collector pipelines — but not the OTLP metrics JSON payload shape/semantic integrity that SDKs/exporters actually emit.

### GitHub landscape (observed)

- `gh search repos --language=python --topic=observability` returns dominant platforms (MLflow, Prefect, Logfire, OpenLLMetry, Robusta) — full platforms, not narrow CI gates.
- `gh search repos "otlp metrics json lint"` / `"otlp metrics validator"` / `"otel metrics schema validation"` returned no strong, focused offline CLI linter for OTLP metrics JSON payload conformance.
- OTel Collector components validate at runtime inside the collector; they are not portable "drop a JSON file, get SARIF" CI gates.
- `opentelemetry-specification` issue search surfaces ongoing ambiguity around data-model semantics/attributes (e.g. #5375 on attribute definitions), reinforcing that semantic misuse is common.

### Why this is not a toy

A metrics payload conformance gate is a production control point:

1. **SDK/exporter CI** — fixture-based contract tests for instrumentation libraries.
2. **Collector ingress preflight** — reject bad payloads before they poison a pipeline.
3. **Platform observability teams** — enforce attribute/temporality policy across services.
4. **Vendor migrations** — catch delta/cumulative/histogram incompatibilities before switching backends.
5. **AI/agent-generated instrumentation** — deterministic guardrail against plausible-but-invalid metric payloads.

## Target users

- SRE/observability platform engineers operating OTel pipelines
- SDK/instrumentation maintainers
- Backend teams adding custom metrics
- CI/platform engineers enforcing telemetry quality gates

## Differentiation

| Existing | Limitation | baysoz-otlpmetricgate |
|---|---|---|
| OTel Collector runtime validation | Requires collector/runtime; not a portable file gate; limited semantic checks | Offline, single-file CLI, CI exit codes, SARIF |
| Backend ingestion errors | After-the-fact, vendor-specific, slow feedback | Pre-ingest, deterministic, local |
| `baysoz-metricpact` | Prometheus/OpenMetrics exposition diff | OTLP metrics JSON payload conformance |
| `baysoz-cardguard` | Prometheus label risk | OTLP attribute + metric semantic rules |
| Generic JSON schema checks | Shape-only; misses temporality/monotonicity/bucket math | Semantic/data-model rules (MC001-MC022) |

## MVP scope (this release)

- Input: OTLP/JSON metrics payload (`resourceMetrics` shape) from file or stdin
- Deterministic rule engine with stable IDs and severities
- Checks: structure, resource/scope presence, metric identity uniqueness, temporality validity, monotonic cumulative non-decrease, gauge temporality misuse, histogram bucket/count/min/max coherence, exponential histogram count coherence, timestamp/value validity, attribute key sanity, cross-scope temporality conflict, high-cardinality attribute warning, maintainability metadata warning
- Output: text / JSON / SARIF 2.1.0
- Exit policy: `--fail-on error|warning|never`
- No network, no collectors, no heavy deps

## Non-goals

- Not a full OTLP protobuf decoder (JSON-first; protobuf can be added later)
- Not a metrics backend or collector
- Not a live scraper/exporter
- Not a semantic-convention completeness checker for every metric (covered partly by semconvproof for traces; future extension)

## Risk & ethics

The tool is defensive and deterministic. It does not generate telemetry, contact networks, or require credentials. It flags risky high-cardinality keys as warnings (policy signal), not as data exfiltration.

## Success criteria

- Runs offline on Python 3.13+ with zero runtime deps
- Deterministic findings and SARIF output suitable for CI
- Catches real-world failure classes (counter reset, bucket mismatch, duplicate identity, temporality conflict)
- Clear rule IDs and evidence for developer action
- All quality gates pass: pytest, ruff (E,F,W,S,B), semgrep p/default
