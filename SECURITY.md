# Security Policy — baysoz-otlpmetricgate

**Baysöz Labs** (`baysozlabs@proton.me`)

## Scope

`baysoz-otlpmetricgate` is an offline CLI/library that analyzes OTLP metrics JSON payloads supplied by the user.

## Security model

- **Offline by design:** no network calls, no telemetry, no remote fetches.
- **Untrusted input:** all payloads are treated as untrusted. Parsing uses Python stdlib `json`; no code execution, no deserialization of executable formats.
- **No shell execution:** the tool does not invoke subprocesses.
- **Bounded behavior:** `--max-findings` limits emitted findings; analysis is linear over the in-memory structure.
- **Safe output:** reports are written only to explicit `--output` path or stdout.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |

## Reporting a vulnerability

Please report security issues privately to **Baysöz Labs** at `baysozlabs@proton.me`.

Include:
- affected version
- reproduction input/file (if safe to share)
- impact assessment
- suggested fix (optional)

We will acknowledge reports and work on a fix. Please do not open public issues for undisclosed vulnerabilities.

## Secure development controls

- `ruff` lint with security/bugbear rules (`S`, `B`) in CI
- `semgrep --config p/default --error` in CI
- Unit tests covering malformed and adversarial payload shapes
- No runtime third-party dependencies
