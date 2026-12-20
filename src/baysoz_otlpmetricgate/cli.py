from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .engine import scan_file, scan_payload
from .model import RULES
from .sarif import to_sarif

BANNER = "Baysöz Labs <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="baysoz-otlpmetricgate",
        description=(
            "Offline OTLP metrics JSON conformance oracle with deterministic SARIF CI gates. "
            "Built by Baysöz Labs <baysozlabs@proton.me>."
        ),
        epilog=f"Attribution: {BANNER}",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"baysoz-otlpmetricgate {__version__} — {BANNER}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser(
        "scan",
        help="Scan an OTLP/JSON metrics payload for conformance issues",
        description="Scan OTLP metrics JSON and emit text, JSON, or SARIF. Built by Baysöz Labs.",
    )
    scan.add_argument(
        "input",
        nargs="?",
        help="Path to OTLP metrics JSON file (or '-' for stdin)",
    )
    scan.add_argument(
        "--format",
        choices=["text", "json", "sarif"],
        default="text",
        help="Output format (default: text)",
    )
    scan.add_argument(
        "--output",
        "-o",
        help="Write report to file instead of stdout",
    )
    scan.add_argument(
        "--fail-on",
        choices=["error", "warning", "never"],
        default="error",
        help="Exit non-zero when findings at/above this severity exist (default: error)",
    )
    scan.add_argument(
        "--max-findings",
        type=int,
        default=500,
        help="Maximum findings to emit (default: 500)",
    )

    rules = sub.add_parser("rules", help="List conformance rules")
    rules.add_argument("--format", choices=["text", "json"], default="text")

    return parser


def _emit(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")


def _render_text(result_dict: dict[str, Any], source: str) -> str:
    lines: list[str] = []
    lines.append("baysoz-otlpmetricgate scan report")
    lines.append(f"Source: {source}")
    lines.append(f"Status: {'PASS' if result_dict['ok'] else 'FAIL'}")
    counts = result_dict["counts"]
    lines.append(
        f"Findings: {sum(counts.values())} "
        f"(error={counts['error']}, warning={counts['warning']}, note={counts['note']})"
    )
    lines.append("")
    for f in result_dict["findings"]:
        lines.append(f"[{f['severity'].upper()}] {f['rule_id']} {f['location']} - {f['message']}")
        if f.get("evidence"):
            lines.append(f"  evidence: {json.dumps(f['evidence'], sort_keys=True)}")
    if not result_dict["findings"]:
        lines.append("No findings. Payload conforms to baysoz-otlpmetricgate checks.")
    lines.append("")
    lines.append(f"Powered by {BANNER}")
    return "\n".join(lines)


def _should_fail(result_dict: dict[str, Any], fail_on: str) -> bool:
    counts = result_dict["counts"]
    if fail_on == "never":
        return False
    if fail_on == "warning":
        return (counts.get("error", 0) + counts.get("warning", 0)) > 0
    return counts.get("error", 0) > 0


def _cmd_scan(args: argparse.Namespace) -> int:
    raw_input = args.input
    if raw_input is None or raw_input == "-":
        source = "<stdin>"
        try:
            payload = json.loads(sys.stdin.read())
        except json.JSONDecodeError as exc:
            # build manual error via scan_payload path
            from .engine import ScanResult
            from .model import Finding

            r = ScanResult(
                source=source,
                findings=[
                    Finding(
                        rule_id="MC001",
                        severity="error",
                        message=f"invalid JSON: {exc.msg} at line {exc.lineno} col {exc.colno}",
                        location="$",
                        evidence={"line": exc.lineno, "column": exc.colno},
                    )
                ],
            )
            result_dict = r.to_dict()
            return _emit_result(result_dict, source, args, r)
        result = scan_payload(payload, source=source)
    else:
        result = scan_file(raw_input)

    result_dict = result.to_dict()
    return _emit_result(result_dict, result.source, args, result)


def _emit_result(
    result_dict: dict[str, Any],
    source: str,
    args: argparse.Namespace,
    result: Any,
) -> int:
    # cap findings
    max_findings = max(0, int(args.max_findings))
    capped = dict(result_dict)
    capped["findings"] = list(result_dict["findings"])[:max_findings]
    capped["findings_emitted"] = len(capped["findings"])
    capped["findings_total"] = len(result_dict["findings"])
    capped["truncated"] = capped["findings_total"] > capped["findings_emitted"]

    fmt = args.format
    if fmt == "json":
        text = json.dumps(capped, indent=2, ensure_ascii=False) + "\n"
    elif fmt == "sarif":
        # SARIF should reflect emitted findings; rebuild minimal result view
        from .engine import ScanResult

        sarif_result = ScanResult(source=source, findings=list(result.findings)[:max_findings])
        text = json.dumps(to_sarif(sarif_result), indent=2, ensure_ascii=False) + "\n"
    else:
        text = _render_text(capped, source) + "\n"
    _emit(text, args.output)
    return 1 if _should_fail(result_dict, args.fail_on) else 0


def _cmd_rules(args: argparse.Namespace) -> int:
    rows = [
        {"rule_id": r.rule_id, "severity": r.severity, "description": r.description}
        for r in RULES
    ]
    if args.format == "json":
        _emit(json.dumps({"rules": rows, "powered_by": BANNER}, indent=2) + "\n", None)
    else:
        lines = ["baysoz-otlpmetricgate rules", f"Powered by {BANNER}", ""]
        for r in rows:
            lines.append(f"{r['rule_id']} [{r['severity']}] {r['description']}")
        _emit("\n".join(lines) + "\n", None)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _cmd_scan(args)
    if args.command == "rules":
        return _cmd_rules(args)
    parser.print_help()
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
