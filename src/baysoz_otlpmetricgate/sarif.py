from __future__ import annotations

from typing import Any

from .engine import ScanResult
from .model import RULES

SARIF_SCHEMA = (
    "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/"
    "sarif-2.1/schema/sarif-schema-2.1.0.json"
)


def _level(severity: str) -> str:
    if severity == "error":
        return "error"
    if severity == "warning":
        return "warning"
    return "note"


def to_sarif(result: ScanResult) -> dict[str, Any]:
    rules = []
    for r in RULES:
        rules.append(
            {
                "id": r.rule_id,
                "name": r.rule_id,
                "shortDescription": {"text": r.description},
                "fullDescription": {"text": r.description},
                "defaultConfiguration": {"level": _level(r.severity)},
                "properties": {"severity": r.severity},
            }
        )
    results = []
    for f in result.findings:
        results.append(
            {
                "ruleId": f.rule_id,
                "level": _level(f.severity),
                "message": {"text": f.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": result.source},
                            "region": {"startLine": 1, "startColumn": 1},
                        },
                        "logicalLocations": [{"name": f.location, "kind": "object"}],
                    }
                ],
                "properties": {"evidence": f.evidence, "location": f.location},
            }
        )
    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "baysoz-otlpmetricgate",
                        "informationUri": "https://github.com/yazilimbaysoz-svg/baysoz-otlpmetricgate",
                        "version": "0.1.0",
                        "rules": rules,
                    }
                },
                "invocations": [{"executionSuccessful": True}],
                "results": results,
            }
        ],
    }
