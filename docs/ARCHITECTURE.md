# Architecture — baysoz-otlpmetricgate

**Baysöz Labs** (`baysozlabs@proton.me`)

## Overview

`baysoz-otlpmetricgate` is a small, deterministic offline analyzer for OTLP metrics JSON payloads. It is structured as a pure library plus a thin CLI.

## Components

```text
src/baysoz_metriccanon/
  __init__.py   # version/identity metadata
  model.py      # Rule + Finding dataclasses, rule registry, constants
  engine.py     # validation engine: scan_payload / scan_file
  sarif.py      # SARIF 2.1.0 renderer
  cli.py        # argparse CLI (scan, rules), output formatting, exit policy
```

## Data flow

1. **Input**: JSON file path or stdin.
2. **Parse**: JSON is parsed with `json.loads`; parse/shape errors become `MC001` findings (no crash).
3. **Validate**: `_Validator` walks the OTLP structure (`resourceMetrics -> scopeMetrics -> metrics -> dataPoints`) and emits `Finding` objects with stable rule IDs, severity, location path, and evidence.
4. **Aggregate**: findings are sorted deterministically (error, warning, note, rule_id, location).
5. **Render**: text, JSON, or SARIF 2.1.0.
6. **Gate**: exit code is computed by `--fail-on` policy (`error` default).

## Rule engine design

- **Stable IDs** (`MC001`-`MC022`) decouple policy from message text.
- **Severity** is rule-owned (`error`/`warning`) so CI policy is predictable.
- **Evidence** carries small structured context (values, counts, names) for debugging without re-reading the payload.
- **Location** uses JSONPath-like strings (`$.resourceMetrics[0]...`) to pinpoint the offending node.

## Key checks

| Rule | Class | Rationale |
|---|---|---|
| MC001-MC005 | Structure | Payload must be traversable and typed correctly |
| MC006-MC007 | Naming | Empty/invalid metric names break instrument identity |
| MC008 | Identity | Duplicate metric identity is undefined merge behavior |
| MC009-MC011 | Sum semantics | Temporality/monotonicity invariants protect rates |
| MC012-MC014 | Histogram semantics | Bucket/count/min/max math must be coherent |
| MC015-MC016 | Data point validity | Timestamps/values must be finite and representable |
| MC017 | Attribute hygiene | Empty/non-string keys are unsafe |
| MC018 | Cross-scope conflict | Same metric with conflicting temporality corrupts aggregation |
| MC019 | Gauge semantics | Gauges must not declare temporality |
| MC020 | Maintainability | Missing unit/description hurts operator comprehension |
| MC021 | Exp histogram | Count/bucket consistency required |
| MC022 | Cardinality risk | High-risk identity keys on metrics are cost/perf footguns |

## Determinism & safety

- No network access, no filesystem writes except explicit `--output`.
- No `eval`/shell execution; JSON parsed via stdlib.
- Pure functions over in-memory data; same input => same output.
- Bounded output via `--max-findings`.

## Extensibility

Future rules can be added by:
1. Declaring a `Rule` in `model.py`.
2. Emitting findings in `engine.py`.
3. Adding tests in `tests/`.
4. Updating README rule list.

Potential extensions: OTLP protobuf input, semantic-convention registry checks, baseline suppression file, per-rule severity overrides.
