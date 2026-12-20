# baysoz-otlpmetricgate

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue.svg)](pyproject.toml)

Offline **OTLP metrics JSON** conformance oracle with deterministic text, JSON, and SARIF 2.1.0 CI gates.

Built by **Baysöz Labs** (`baysozlabs@proton.me`) — https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate

## Why this exists

OpenTelemetry metrics pipelines fail in ways that are expensive and silent: monotonic cumulative sums reset without a new start time, histogram bucket counts disagree with totals, duplicate metric identities collide across scopes, temporality flips between delta and cumulative, and high-cardinality attributes leak into metric labels. Most of these errors only surface after ingestion, when dashboards drift or backends reject data.

`baysoz-otlpmetricgate` gives teams a local, offline, zero-dependency gate that checks OTLP JSON metrics payloads before they ship to a collector or backend. It is designed for CI, SDK contract tests, exporter fixtures, and observability platform review workflows.

## Features

- Deterministic offline conformance checks for OTLP/JSON `resourceMetrics` payloads
- Detects structural/schema-shape issues, temporality conflicts, monotonic-sum regressions, histogram/exponential-histogram inconsistencies, invalid timestamps/values, and risky high-cardinality attributes
- CI-friendly outputs: human text, machine JSON, and SARIF 2.1.0
- Stable rule IDs (`MC001`–`MC022`) for policy baselines and suppressions
- Zero runtime dependencies, Python 3.13+, fast local execution

## Install

```bash
uv venv
uv pip install -e .
```

Or run directly from source with `uv run baysoz-otlpmetricgate ...`.

## Usage

```bash
# Scan a payload file (text report)
uv run baysoz-otlpmetricgate scan metrics.json

# Emit machine-readable JSON
uv run baysoz-otlpmetricgate scan metrics.json --format json

# Emit SARIF for CI/code scanning ingestion
uv run baysoz-otlpmetricgate scan metrics.json --format sarif -o metriccanon.sarif

# Control gate severity
uv run baysoz-otlpmetricgate scan metrics.json --fail-on warning

# List rules
uv run baysoz-otlpmetricgate rules
```

## Real CLI output

```text
$ uv run baysoz-otlpmetricgate --version
baysoz-otlpmetricgate 0.1.0 — Baysöz Labs <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate

$ uv run baysoz-otlpmetricgate rules --format text
baysoz-otlpmetricgate rules
Powered by Baysöz Labs <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate

MC001 [error] Payload must be a JSON object with resourceMetrics array
MC002 [error] resourceMetrics entry must contain a resource object
MC003 [warning] Resource attributes should include service.name
MC004 [error] scopeMetrics entry must contain scope and metrics arrays
MC005 [error] Metric must declare exactly one data field
MC006 [error] Metric name must be a non-empty string
MC007 [warning] Metric name should follow OTLP instrument naming (lowercase, [a-z0-9_.-])
MC008 [error] Duplicate metric identity within same resource+scope (name+type+temporality)
MC009 [error] Sum metric temporality must be AGGREGATION_TEMPORALITY_DELTA or CUMULATIVE
MC010 [error] Sum metric with isMonotonic=true must not contain negative data points
MC011 [error] Cumulative monotonic sum must not decrease across data points in same series
MC012 [error] Histogram bucketCounts length must equal explicitBounds length + 1
MC013 [error] Histogram count must equal sum(bucketCounts)
MC014 [error] Histogram min/max must be consistent with count and bounds
MC015 [error] Data point timeUnixNano must be a non-negative integer-like value
MC016 [error] Data point value must be finite (no NaN/Inf)
MC017 [warning] Data point attributes should not use empty or non-string keys
MC018 [error] Conflicting temporality for same metric identity across resources/scopes
MC019 [error] Gauge data points must not declare aggregationTemporality
MC020 [warning] Metric description or unit should be present
MC021 [error] ExponentialHistogram scale/count/bucket consistency is invalid
MC022 [warning] High-cardinality attribute key detected on metric data point

$ uv run baysoz-otlpmetricgate scan bad-metrics.json --format text
baysoz-otlpmetricgate scan report
Source: bad-metrics.json
Status: FAIL
Findings: 2 (error=2, warning=0, note=0)

[ERROR] MC010 $.resourceMetrics[0].scopeMetrics[0].metrics[0].sum.dataPoints[1] - monotonic sum data point must not be negative
  evidence: {"name":"http.server.requests","value":-1.0}
[ERROR] MC011 $.resourceMetrics[0].scopeMetrics[0].metrics[0].sum.dataPoints[1] - cumulative monotonic sum decreased for same series
  evidence: {"current":-1.0,"name":"http.server.requests","previous":10.0}

Powered by Baysöz Labs <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate
```

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for component design and data flow.

```mermaid
flowchart LR
    A[OTLP Metrics JSON file/stdin] --> B[CLI]
    B --> C[Parser + Shape Validation]
    C --> D[Conformance Engine]
    D --> E[Findings Model]
    E --> F[Text Renderer]
    E --> G[JSON Renderer]
    E --> H[SARIF 2.1.0 Renderer]
    F --> I[stdout/file + exit code]
    G --> I
    H --> I
```

## Rule model

- `error`: contract violation likely to break ingestion, query correctness, or semantics
- `warning`: risky but potentially valid payload; can be gated with `--fail-on warning`
- `note`: informational (reserved for future rules)

## Development

```bash
uv venv
uv pip install -e .
uv pip install pytest ruff
uv run pytest -q
uv run ruff check --select E,F,W,S,B .
uvx --from semgrep semgrep --config p/default --error .
```

## Security

See [SECURITY.md](SECURITY.md). The tool is offline, performs no network calls, and treats input as untrusted data.

## License

MIT © 2026 Baysöz Labs <baysozlabs@proton.me>. See [LICENSE](LICENSE).
