from pathlib import Path

import pytest

from health.jsonl import append_records, read_records
from health.schema import event, sample, validate_record


def test_sample_and_event_validate():
    s = sample("gateway", "soc_temp_c", 50.0, "C")
    e = event("network", "wifi_reconnect", severity="warning", detail={"x": 1})
    validate_record(s)
    validate_record(e)
    assert s["kind"] == "sample"
    assert e["event_kind"] == "wifi_reconnect"


def test_validate_rejects_bad():
    with pytest.raises(ValueError):
        validate_record({"kind": "sample", "ts": "t", "source": "x"})


def test_jsonl_roundtrip(tmp_path: Path):
    path = tmp_path / "health.jsonl"
    n = append_records(
        path,
        [
            sample("gateway", "soc_temp_c", 41.2, "C", ts="2026-01-01T00:00:00+00:00"),
            event("gateway", "boot", ts="2026-01-01T00:00:01+00:00"),
        ],
    )
    assert n == 2
    rows = read_records(path)
    assert len(rows) == 2
    assert rows[0]["metric"] == "soc_temp_c"
    assert rows[1]["event_kind"] == "boot"
