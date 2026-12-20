from __future__ import annotations

import json
from pathlib import Path

from baysoz_otlpmetricgate.cli import main


def _write(path: Path, payload: dict) -> str:
    p = path / "payload.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    return str(p)


def _good_payload() -> dict:
    return {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "svc"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "ok.counter",
                                "unit": "1",
                                "description": "ok",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_DELTA",
                                    "isMonotonic": True,
                                    "dataPoints": [{"timeUnixNano": "1", "asInt": "1"}],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }


def _bad_payload() -> dict:
    p = _good_payload()
    p["resourceMetrics"][0]["scopeMetrics"][0]["metrics"][0]["sum"]["dataPoints"][0]["asInt"] = "-1"
    return p


def test_cli_scan_text_pass(tmp_path: Path, capsys):
    path = _write(tmp_path, _good_payload())
    code = main(["scan", path, "--format", "text"])
    out = capsys.readouterr().out
    assert code == 0
    assert "Status: PASS" in out
    assert "Baysöz Labs" in out


def test_cli_scan_json_fail(tmp_path: Path, capsys):
    path = _write(tmp_path, _bad_payload())
    code = main(["scan", path, "--format", "json"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert code == 1
    assert data["ok"] is False
    assert data["counts"]["error"] >= 1


def test_cli_scan_sarif_output(tmp_path: Path, capsys):
    path = _write(tmp_path, _bad_payload())
    code = main(["scan", path, "--format", "sarif"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert code == 1
    assert data["version"] == "2.1.0"
    assert data["runs"][0]["tool"]["driver"]["name"] == "baysoz-otlpmetricgate"
    assert data["runs"][0]["results"]


def test_cli_rules_json(capsys):
    code = main(["rules", "--format", "json"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert code == 0
    assert any(r["rule_id"] == "MC001" for r in data["rules"])
    assert "Baysöz Labs" in data["powered_by"]


def test_cli_fail_on_never(tmp_path: Path, capsys):
    path = _write(tmp_path, _bad_payload())
    code = main(["scan", path, "--fail-on", "never"])
    _ = capsys.readouterr().out
    assert code == 0
