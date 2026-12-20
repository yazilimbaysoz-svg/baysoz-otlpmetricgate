from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .model import (
    DATA_FIELDS,
    HIGH_CARDINALITY_KEYS,
    RULE_INDEX,
    TEMPORALITY_ALLOWED,
    TEMPORALITY_UNSPECIFIED,
    Finding,
)

_NAME_RE = re.compile(r"^[a-z][a-z0-9_.\-/]{0,254}$")


@dataclass(slots=True)
class ScanResult:
    source: str
    findings: list[Finding]

    @property
    def ok(self) -> bool:
        return not any(f.severity == "error" for f in self.findings)

    def counts(self) -> dict[str, int]:
        out = {"error": 0, "warning": 0, "note": 0}
        for f in self.findings:
            out[f.severity] = out.get(f.severity, 0) + 1
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "ok": self.ok,
            "counts": self.counts(),
            "findings": [f.to_dict() for f in self.findings],
        }


def _is_int_like(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, str) and value.isdigit():
        return True
    return False


def _to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _is_finite_number(value: Any) -> bool:
    n = _to_float(value)
    return n is not None and math.isfinite(n)


def _attr_key(attr: Any) -> str | None:
    if not isinstance(attr, dict):
        return None
    key = attr.get("key")
    if isinstance(key, str):
        return key
    return None


def _extract_attr_map(attrs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(attrs, list):
        return out
    for a in attrs:
        k = _attr_key(a)
        if k is not None:
            out[k] = a.get("value")
    return out


def _f(rule_id: str, location: str, message: str, **evidence: Any) -> Finding:
    rule = RULE_INDEX[rule_id]
    return Finding(
        rule_id=rule_id,
        severity=rule.severity,
        message=message,
        location=location,
        evidence=evidence,
    )


class _Validator:
    def __init__(self, source: str) -> None:
        self.source = source
        self.findings: list[Finding] = []
        self._identities: dict[tuple[str, str, str, str], str] = {}
        self._global_temporality: dict[tuple[str, str], set[str]] = {}

    def add(self, rule_id: str, location: str, message: str, **evidence: Any) -> None:
        self.findings.append(_f(rule_id, location, message, **evidence))

    def validate(self, payload: Any) -> list[Finding]:
        if not isinstance(payload, dict):
            self.add("MC001", "$", "Top-level payload must be a JSON object")
            return self.findings
        rms = payload.get("resourceMetrics")
        if not isinstance(rms, list):
            self.add("MC001", "$.resourceMetrics", "resourceMetrics must be an array")
            return self.findings
        for i, rm in enumerate(rms):
            self._validate_resource_metrics(rm, f"$.resourceMetrics[{i}]")
        self._check_global_temporality_conflicts()
        return self.findings

    def _validate_resource_metrics(self, rm: Any, loc: str) -> None:
        if not isinstance(rm, dict):
            self.add("MC002", loc, "resourceMetrics entry must be an object")
            return
        resource = rm.get("resource")
        if not isinstance(resource, dict):
            self.add("MC002", f"{loc}.resource", "resource must be an object")
        else:
            attrs = resource.get("attributes", [])
            attr_map = _extract_attr_map(attrs)
            if "service.name" not in attr_map:
                self.add(
                    "MC003",
                    f"{loc}.resource.attributes",
                    "resource is missing service.name attribute",
                )
            self._validate_attribute_keys(attrs, f"{loc}.resource.attributes")
        sms = rm.get("scopeMetrics")
        if not isinstance(sms, list):
            self.add("MC004", f"{loc}.scopeMetrics", "scopeMetrics must be an array")
            return
        for j, sm in enumerate(sms):
            self._validate_scope_metrics(sm, f"{loc}.scopeMetrics[{j}]", loc)

    def _validate_scope_metrics(self, sm: Any, loc: str, resource_loc: str) -> None:
        if not isinstance(sm, dict):
            self.add("MC004", loc, "scopeMetrics entry must be an object")
            return
        scope = sm.get("scope")
        if not isinstance(scope, dict):
            self.add("MC004", f"{loc}.scope", "scope must be an object")
        metrics = sm.get("metrics")
        if not isinstance(metrics, list):
            self.add("MC004", f"{loc}.metrics", "metrics must be an array")
            return
        for k, metric in enumerate(metrics):
            self._validate_metric(metric, f"{loc}.metrics[{k}]", resource_loc, loc)

    def _validate_metric(self, metric: Any, loc: str, resource_loc: str, scope_loc: str) -> None:
        if not isinstance(metric, dict):
            self.add("MC005", loc, "metric entry must be an object")
            return
        name = metric.get("name")
        if not isinstance(name, str) or not name.strip():
            self.add("MC006", f"{loc}.name", "metric name must be a non-empty string")
            name_key = "<invalid>"
        else:
            name_key = name
            if not _NAME_RE.match(name):
                self.add(
                    "MC007",
                    f"{loc}.name",
                    "metric name should use lowercase instrument naming",
                    name=name,
                )
        if not isinstance(metric.get("description"), str) or not metric.get("description"):
            if not isinstance(metric.get("unit"), str) or not metric.get("unit"):
                self.add(
                    "MC020",
                    loc,
                    "metric should declare description or unit",
                    name=name_key,
                )

        present = [f for f in DATA_FIELDS if f in metric]
        if len(present) != 1:
            self.add(
                "MC005",
                loc,
                "metric must declare exactly one data field",
                present=present,
                name=name_key,
            )
            return
        data_field = present[0]
        data = metric.get(data_field)
        if not isinstance(data, dict):
            self.add("MC005", f"{loc}.{data_field}", "metric data field must be an object")
            return

        temporality = self._extract_temporality(data_field, data, f"{loc}.{data_field}", name_key)
        identity = (resource_loc, scope_loc, name_key, f"{data_field}:{temporality}")
        if identity in self._identities:
            self.add(
                "MC008",
                loc,
                "duplicate metric identity within same resource+scope",
                name=name_key,
                data_field=data_field,
                temporality=temporality,
                first_seen=self._identities[identity],
            )
        else:
            self._identities[identity] = loc

        gkey = (name_key, data_field)
        self._global_temporality.setdefault(gkey, set()).add(str(temporality))

        points = data.get("dataPoints")
        if not isinstance(points, list):
            self.add("MC005", f"{loc}.{data_field}.dataPoints", "dataPoints must be an array")
            return

        if data_field == "sum":
            self._validate_sum(metric, data, points, f"{loc}.sum", name_key)
        elif data_field == "gauge":
            self._validate_gauge(data, points, f"{loc}.gauge", name_key)
        elif data_field == "histogram":
            self._validate_histogram(data, points, f"{loc}.histogram", name_key)
        elif data_field == "exponentialHistogram":
            self._validate_exponential_histogram(
                data, points, f"{loc}.exponentialHistogram", name_key
            )
        elif data_field == "summary":
            self._validate_summary(points, f"{loc}.summary", name_key)

    def _extract_temporality(
        self, data_field: str, data: dict[str, Any], loc: str, name: str
    ) -> str:
        if data_field in ("sum", "histogram", "exponentialHistogram"):
            t = data.get("aggregationTemporality")
            if t in TEMPORALITY_UNSPECIFIED:
                self.add(
                    "MC009",
                    f"{loc}.aggregationTemporality",
                    "aggregationTemporality must be DELTA or CUMULATIVE",
                    name=name,
                    value=t,
                )
                return "UNSPECIFIED"
            if t not in TEMPORALITY_ALLOWED:
                self.add(
                    "MC009",
                    f"{loc}.aggregationTemporality",
                    "aggregationTemporality is invalid",
                    name=name,
                    value=t,
                )
                return str(t)
            return str(t)
        return "NONE"

    def _validate_attribute_keys(self, attrs: Any, loc: str) -> None:
        if not isinstance(attrs, list):
            return
        for idx, attr in enumerate(attrs):
            if not isinstance(attr, dict):
                self.add("MC017", f"{loc}[{idx}]", "attribute must be an object")
                continue
            key = attr.get("key")
            if not isinstance(key, str) or not key.strip():
                self.add("MC017", f"{loc}[{idx}].key", "attribute key must be a non-empty string")

    def _check_point_common(self, point: Any, loc: str, name: str) -> dict[str, Any] | None:
        if not isinstance(point, dict):
            self.add("MC015", loc, "data point must be an object", name=name)
            return None
        ts = point.get("timeUnixNano")
        if ts is None or not _is_int_like(ts) or (_to_int(ts) is not None and _to_int(ts) < 0):
            self.add(
                "MC015",
                f"{loc}.timeUnixNano",
                "timeUnixNano must be a non-negative integer-like value",
                name=name,
                value=ts,
            )
        attrs = point.get("attributes", [])
        self._validate_attribute_keys(attrs, f"{loc}.attributes")
        if isinstance(attrs, list):
            for attr in attrs:
                key = _attr_key(attr)
                if key in HIGH_CARDINALITY_KEYS:
                    self.add(
                        "MC022",
                        f"{loc}.attributes",
                        "high-cardinality attribute key on metric data point",
                        name=name,
                        key=key,
                    )
        return point

    def _series_key(self, point: dict[str, Any]) -> str:
        attrs = point.get("attributes", [])
        pairs: list[tuple[str, str]] = []
        if isinstance(attrs, list):
            for attr in attrs:
                if isinstance(attr, dict):
                    k = attr.get("key")
                    if isinstance(k, str):
                        pairs.append((k, json.dumps(attr.get("value"), sort_keys=True)))
        pairs.sort()
        return "|".join(f"{k}={v}" for k, v in pairs)

    def _point_value(self, point: dict[str, Any]) -> float | None:
        if "asDouble" in point:
            return _to_float(point.get("asDouble"))
        if "asInt" in point:
            return _to_float(point.get("asInt"))
        return None

    def _validate_sum(
        self,
        metric: dict[str, Any],
        data: dict[str, Any],
        points: list[Any],
        loc: str,
        name: str,
    ) -> None:
        is_monotonic = bool(data.get("isMonotonic", False))
        temporality = str(data.get("aggregationTemporality"))
        series_last: dict[str, tuple[int, float]] = {}
        for i, point in enumerate(points):
            p = self._check_point_common(point, f"{loc}.dataPoints[{i}]", name)
            if p is None:
                continue
            val = self._point_value(p)
            if val is None or not _is_finite_number(val):
                self.add(
                    "MC016",
                    f"{loc}.dataPoints[{i}]",
                    "sum data point must have finite asInt/asDouble value",
                    name=name,
                )
                continue
            if is_monotonic and val < 0:
                self.add(
                    "MC010",
                    f"{loc}.dataPoints[{i}]",
                    "monotonic sum data point must not be negative",
                    name=name,
                    value=val,
                )
            ts = _to_int(p.get("timeUnixNano")) or 0
            sk = self._series_key(p)
            if (
                is_monotonic
                and temporality in ("AGGREGATION_TEMPORALITY_CUMULATIVE", "2")
                and sk in series_last
            ):
                last_ts, last_val = series_last[sk]
                if ts >= last_ts and val < last_val:
                    self.add(
                        "MC011",
                        f"{loc}.dataPoints[{i}]",
                        "cumulative monotonic sum decreased for same series",
                        name=name,
                        previous=last_val,
                        current=val,
                    )
            series_last[sk] = (ts, val)

    def _validate_gauge(self, data: dict[str, Any], points: list[Any], loc: str, name: str) -> None:
        if "aggregationTemporality" in data:
            self.add(
                "MC019",
                f"{loc}.aggregationTemporality",
                "gauge must not declare aggregationTemporality",
                name=name,
            )
        for i, point in enumerate(points):
            p = self._check_point_common(point, f"{loc}.dataPoints[{i}]", name)
            if p is None:
                continue
            val = self._point_value(p)
            if val is None or not _is_finite_number(val):
                self.add(
                    "MC016",
                    f"{loc}.dataPoints[{i}]",
                    "gauge data point must have finite asInt/asDouble value",
                    name=name,
                )

    def _validate_histogram(
        self, data: dict[str, Any], points: list[Any], loc: str, name: str
    ) -> None:
        for i, point in enumerate(points):
            p = self._check_point_common(point, f"{loc}.dataPoints[{i}]", name)
            if p is None:
                continue
            bounds = p.get("explicitBounds", [])
            counts = p.get("bucketCounts", [])
            if not isinstance(bounds, list) or not isinstance(counts, list):
                self.add(
                    "MC012",
                    f"{loc}.dataPoints[{i}]",
                    "explicitBounds and bucketCounts must be arrays",
                    name=name,
                )
                continue
            if len(counts) != len(bounds) + 1:
                self.add(
                    "MC012",
                    f"{loc}.dataPoints[{i}]",
                    "bucketCounts length must equal explicitBounds length + 1",
                    name=name,
                    bucket_counts=len(counts),
                    explicit_bounds=len(bounds),
                )
            int_counts: list[int] = []
            bad_count = False
            for c in counts:
                ci = _to_int(c)
                if ci is None or ci < 0:
                    bad_count = True
                else:
                    int_counts.append(ci)
            count_val = _to_int(p.get("count"))
            if bad_count or count_val is None:
                self.add(
                    "MC013",
                    f"{loc}.dataPoints[{i}]",
                    "histogram count/bucketCounts must be non-negative integers",
                    name=name,
                )
            else:
                if sum(int_counts) != count_val:
                    self.add(
                        "MC013",
                        f"{loc}.dataPoints[{i}]",
                        "histogram count must equal sum(bucketCounts)",
                        name=name,
                        count=count_val,
                        bucket_sum=sum(int_counts),
                    )
                if count_val > 0:
                    # min/max consistency only when present
                    if "min" in p:
                        min_v = _to_float(p.get("min"))
                        if min_v is None or not math.isfinite(min_v):
                            self.add(
                                "MC014",
                                f"{loc}.dataPoints[{i}].min",
                                "histogram min must be finite",
                                name=name,
                            )
                    if "max" in p:
                        max_v = _to_float(p.get("max"))
                        if max_v is None or not math.isfinite(max_v):
                            self.add(
                                "MC014",
                                f"{loc}.dataPoints[{i}].max",
                                "histogram max must be finite",
                                name=name,
                            )
                    if "min" in p and "max" in p:
                        min_v = _to_float(p.get("min"))
                        max_v = _to_float(p.get("max"))
                        if min_v is not None and max_v is not None and min_v > max_v:
                            self.add(
                                "MC014",
                                f"{loc}.dataPoints[{i}]",
                                "histogram min must be <= max",
                                name=name,
                                min=min_v,
                                max=max_v,
                            )
                if count_val == 0 and ("sum" in p):
                    # sum may be absent or zero; no strict rule, but if finite check
                    sum_v = _to_float(p.get("sum"))
                    if sum_v is not None and not math.isfinite(sum_v):
                        self.add(
                            "MC016",
                            f"{loc}.dataPoints[{i}].sum",
                            "histogram sum must be finite",
                            name=name,
                        )
            # bound ordering
            num_bounds: list[float] = []
            for b in bounds:
                bf = _to_float(b)
                if bf is None or not math.isfinite(bf):
                    self.add(
                        "MC012",
                        f"{loc}.dataPoints[{i}].explicitBounds",
                        "histogram bounds must be finite numbers",
                        name=name,
                    )
                    num_bounds = []
                    break
                num_bounds.append(bf)
            if num_bounds and any(
                num_bounds[i] > num_bounds[i + 1] for i in range(len(num_bounds) - 1)
            ):
                self.add(
                    "MC012",
                    f"{loc}.dataPoints[{i}].explicitBounds",
                    "histogram explicitBounds must be sorted non-decreasing",
                    name=name,
                )

    def _validate_exponential_histogram(
        self, data: dict[str, Any], points: list[Any], loc: str, name: str
    ) -> None:
        for i, point in enumerate(points):
            p = self._check_point_common(point, f"{loc}.dataPoints[{i}]", name)
            if p is None:
                continue
            scale = p.get("scale")
            count = _to_int(p.get("count"))
            if not isinstance(scale, int) or count is None or count < 0:
                self.add(
                    "MC021",
                    f"{loc}.dataPoints[{i}]",
                    "exponentialHistogram requires integer scale and non-negative count",
                    name=name,
                )
                continue
            zero_count = _to_int(p.get("zeroCount")) or 0
            pos = p.get("positive", {})
            neg = p.get("negative", {})
            pos_counts = pos.get("bucketCounts", []) if isinstance(pos, dict) else []
            neg_counts = neg.get("bucketCounts", []) if isinstance(neg, dict) else []
            if not isinstance(pos_counts, list) or not isinstance(neg_counts, list):
                self.add(
                    "MC021",
                    f"{loc}.dataPoints[{i}]",
                    "exponentialHistogram bucketCounts must be arrays",
                    name=name,
                )
                continue
            pos_sum = 0
            neg_sum = 0
            bad = False
            for c in pos_counts:
                ci = _to_int(c)
                if ci is None or ci < 0:
                    bad = True
                    break
                pos_sum += ci
            for c in neg_counts:
                ci = _to_int(c)
                if ci is None or ci < 0:
                    bad = True
                    break
                neg_sum += ci
            if bad or (zero_count + pos_sum + neg_sum != count):
                self.add(
                    "MC021",
                    f"{loc}.dataPoints[{i}]",
                    "exponentialHistogram count must equal zeroCount + sum(bucketCounts)",
                    name=name,
                    count=count,
                    zero_count=zero_count,
                    positive_sum=pos_sum,
                    negative_sum=neg_sum,
                )

    def _validate_summary(self, points: list[Any], loc: str, name: str) -> None:
        for i, point in enumerate(points):
            p = self._check_point_common(point, f"{loc}.dataPoints[{i}]", name)
            if p is None:
                continue
            count = _to_int(p.get("count"))
            if count is None or count < 0:
                self.add(
                    "MC013",
                    f"{loc}.dataPoints[{i}].count",
                    "summary count must be a non-negative integer",
                    name=name,
                )
            qv = p.get("quantileValues", [])
            if not isinstance(qv, list):
                self.add(
                    "MC012",
                    f"{loc}.dataPoints[{i}].quantileValues",
                    "quantileValues must be an array",
                    name=name,
                )
                continue
            last_q = -1.0
            for j, q in enumerate(qv):
                if not isinstance(q, dict):
                    continue
                quantile = _to_float(q.get("quantile"))
                value = _to_float(q.get("value"))
                if quantile is None or quantile < 0.0 or quantile > 1.0:
                    self.add(
                        "MC012",
                        f"{loc}.dataPoints[{i}].quantileValues[{j}]",
                        "quantile must be within [0,1]",
                        name=name,
                    )
                elif quantile < last_q:
                    self.add(
                        "MC012",
                        f"{loc}.dataPoints[{i}].quantileValues[{j}]",
                        "quantile values must be sorted",
                        name=name,
                    )
                else:
                    last_q = quantile
                if value is not None and not math.isfinite(value):
                    self.add(
                        "MC016",
                        f"{loc}.dataPoints[{i}].quantileValues[{j}].value",
                        "quantile value must be finite",
                        name=name,
                    )

    def _check_global_temporality_conflicts(self) -> None:
        for (name, data_field), temporality_values in self._global_temporality.items():
            # ignore NONE for gauges
            filtered = {t for t in temporality_values if t != "NONE"}
            if len(filtered) > 1:
                self.add(
                    "MC018",
                    "$",
                    "same metric identity uses conflicting aggregation temporality across payload",
                    name=name,
                    data_field=data_field,
                    temporalities=sorted(filtered),
                )


def scan_payload(payload: Any, source: str = "<memory>") -> ScanResult:
    validator = _Validator(source=source)
    findings = validator.validate(payload)
    # deterministic ordering
    findings.sort(
        key=lambda f: (
            f.severity != "error",
            f.severity != "warning",
            f.rule_id,
            f.location,
        )
    )
    return ScanResult(source=source, findings=findings)


def scan_file(path: str | Path) -> ScanResult:
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as exc:
        return ScanResult(
            source=str(p),
            findings=[_f("MC001", "$", f"unable to read file: {exc.__class__.__name__}")],
        )
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        return ScanResult(
            source=str(p),
            findings=[
                _f(
                    "MC001",
                    "$",
                    f"invalid JSON: {exc.msg} at line {exc.lineno} col {exc.colno}",
                    line=exc.lineno,
                    column=exc.colno,
                )
            ],
        )
    return scan_payload(payload, source=str(p))
