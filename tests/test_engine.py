from __future__ import annotations


from baysoz_otlpmetricgate.engine import scan_payload


def _ids(result):
    return [f.rule_id for f in result.findings]


def test_valid_cumulative_sum_passes():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "api"}},
                    ]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "my.scope", "version": "1.0"},
                        "metrics": [
                            {
                                "name": "http.server.requests",
                                "unit": "1",
                                "description": "Request count",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_CUMULATIVE",
                                    "isMonotonic": True,
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": "1710000000000000000",
                                            "asInt": "10",
                                            "attributes": [
                                                {
                                                    "key": "http.method",
                                                    "value": {"stringValue": "GET"},
                                                }
                                            ],
                                        },
                                        {
                                            "timeUnixNano": "1710000005000000000",
                                            "asInt": "12",
                                            "attributes": [
                                                {
                                                    "key": "http.method",
                                                    "value": {"stringValue": "GET"},
                                                }
                                            ],
                                        },
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload, source="ok.json")
    assert result.ok
    assert result.findings == []


def test_detects_monotonic_decrease_and_negative():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "requests",
                                "unit": "1",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_CUMULATIVE",
                                    "isMonotonic": True,
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": "100",
                                            "asInt": "10",
                                            "attributes": [
                                                {"key": "k", "value": {"stringValue": "v"}}
                                            ],
                                        },
                                        {
                                            "timeUnixNano": "200",
                                            "asInt": "9",
                                            "attributes": [
                                                {"key": "k", "value": {"stringValue": "v"}}
                                            ],
                                        },
                                        {
                                            "timeUnixNano": "300",
                                            "asInt": "-1",
                                            "attributes": [
                                                {"key": "k", "value": {"stringValue": "v"}}
                                            ],
                                        },
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload)
    ids = _ids(result)
    assert "MC011" in ids
    assert "MC010" in ids
    assert not result.ok


def test_histogram_bucket_mismatch():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "latency",
                                "unit": "ms",
                                "histogram": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_DELTA",
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": "100",
                                            "count": "5",
                                            "sum": 12.0,
                                            "bucketCounts": ["1", "2"],
                                            "explicitBounds": [1.0, 5.0, 10.0],
                                        }
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload)
    ids = _ids(result)
    assert "MC012" in ids
    assert "MC013" in ids


def test_duplicate_metric_identity():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "up",
                                "unit": "1",
                                "gauge": {"dataPoints": [{"timeUnixNano": "1", "asInt": "1"}]},
                            },
                            {
                                "name": "up",
                                "unit": "1",
                                "gauge": {"dataPoints": [{"timeUnixNano": "2", "asInt": "1"}]},
                            },
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload)
    assert "MC008" in _ids(result)


def test_gauge_cannot_have_temporality_and_invalid_value():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "temperature",
                                "unit": "C",
                                "gauge": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_CUMULATIVE",
                                    "dataPoints": [{"timeUnixNano": "1", "asDouble": "NaN"}],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload)
    ids = _ids(result)
    assert "MC019" in ids
    assert "MC016" in ids


def test_conflicting_temporality_across_scopes():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "a"},
                        "metrics": [
                            {
                                "name": "bytes",
                                "unit": "By",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_DELTA",
                                    "isMonotonic": True,
                                    "dataPoints": [{"timeUnixNano": "1", "asInt": "1"}],
                                },
                            }
                        ],
                    },
                    {
                        "scope": {"name": "b"},
                        "metrics": [
                            {
                                "name": "bytes",
                                "unit": "By",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_CUMULATIVE",
                                    "isMonotonic": True,
                                    "dataPoints": [{"timeUnixNano": "1", "asInt": "1"}],
                                },
                            }
                        ],
                    },
                ],
            }
        ]
    }
    result = scan_payload(payload)
    assert "MC018" in _ids(result)


def test_missing_resource_and_bad_shape():
    result = scan_payload({"resourceMetrics": [{"scopeMetrics": []}]})
    ids = _ids(result)
    assert "MC002" in ids


def test_invalid_json_shape():
    result = scan_payload([1, 2, 3])
    assert not result.ok
    assert _ids(result) == ["MC001"]


def test_high_cardinality_key_warning():
    payload = {
        "resourceMetrics": [
            {
                "resource": {
                    "attributes": [{"key": "service.name", "value": {"stringValue": "api"}}]
                },
                "scopeMetrics": [
                    {
                        "scope": {"name": "s"},
                        "metrics": [
                            {
                                "name": "requests",
                                "unit": "1",
                                "sum": {
                                    "aggregationTemporality": "AGGREGATION_TEMPORALITY_DELTA",
                                    "isMonotonic": True,
                                    "dataPoints": [
                                        {
                                            "timeUnixNano": "1",
                                            "asInt": "1",
                                            "attributes": [
                                                {
                                                    "key": "user.id",
                                                    "value": {"stringValue": "u-1"},
                                                }
                                            ],
                                        }
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }
    result = scan_payload(payload)
    assert "MC022" in _ids(result)
    # warning-only should still be ok
    assert result.ok
