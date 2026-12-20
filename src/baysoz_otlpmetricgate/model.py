from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SEVERITY_ORDER = {"error": 0, "warning": 1, "note": 2}


@dataclass(frozen=True, slots=True)
class Finding:
    rule_id: str
    severity: str
    message: str
    location: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "location": self.location,
            "evidence": self.evidence,
        }


@dataclass(frozen=True, slots=True)
class Rule:
    rule_id: str
    severity: str
    description: str


RULES: list[Rule] = [
    Rule("MC001", "error", "Payload must be a JSON object with resourceMetrics array"),
    Rule("MC002", "error", "resourceMetrics entry must contain a resource object"),
    Rule("MC003", "warning", "Resource attributes should include service.name"),
    Rule("MC004", "error", "scopeMetrics entry must contain scope and metrics arrays"),
    Rule("MC005", "error", "Metric must declare exactly one data field"),
    Rule("MC006", "error", "Metric name must be a non-empty string"),
    Rule(
        "MC007",
        "warning",
        "Metric name should follow OTLP instrument naming (lowercase, [a-z0-9_.-])",
    ),
    Rule(
        "MC008",
        "error",
        "Duplicate metric identity within same resource+scope (name+type+temporality)",
    ),
    Rule(
        "MC009",
        "error",
        "Sum metric temporality must be AGGREGATION_TEMPORALITY_DELTA or CUMULATIVE",
    ),
    Rule(
        "MC010",
        "error",
        "Sum metric with isMonotonic=true must not contain negative data points",
    ),
    Rule(
        "MC011",
        "error",
        "Cumulative monotonic sum must not decrease across data points in same series",
    ),
    Rule("MC012", "error", "Histogram bucketCounts length must equal explicitBounds length + 1"),
    Rule("MC013", "error", "Histogram count must equal sum(bucketCounts)"),
    Rule("MC014", "error", "Histogram min/max must be consistent with count and bounds"),
    Rule(
        "MC015",
        "error",
        "Data point timeUnixNano must be a non-negative integer-like value",
    ),
    Rule("MC016", "error", "Data point value must be finite (no NaN/Inf)"),
    Rule("MC017", "warning", "Data point attributes should not use empty or non-string keys"),
    Rule(
        "MC018",
        "error",
        "Conflicting temporality for same metric identity across resources/scopes",
    ),
    Rule("MC019", "error", "Gauge data points must not declare aggregationTemporality"),
    Rule("MC020", "warning", "Metric description or unit should be present"),
    Rule("MC021", "error", "ExponentialHistogram scale/count/bucket consistency is invalid"),
    Rule("MC022", "warning", "High-cardinality attribute key detected on metric data point"),
]

RULE_INDEX: dict[str, Rule] = {r.rule_id: r for r in RULES}

DATA_FIELDS = ("gauge", "sum", "histogram", "exponentialHistogram", "summary")
TEMPORALITY_ALLOWED = {
    "AGGREGATION_TEMPORALITY_CUMULATIVE",
    "AGGREGATION_TEMPORALITY_DELTA",
    1,
    2,
}
TEMPORALITY_UNSPECIFIED = {"AGGREGATION_TEMPORALITY_UNSPECIFIED", 0, None}
HIGH_CARDINALITY_KEYS = {
    "user.id",
    "user_id",
    "userid",
    "session.id",
    "session_id",
    "request.id",
    "request_id",
    "trace_id",
    "span_id",
    "email",
    "ip",
    "client.ip",
    "customer.id",
    "order.id",
    "transaction.id",
}
