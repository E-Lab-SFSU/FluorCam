from datetime import datetime, timezone

from health.plot import series_from_records
from health.schema import event, sample


def test_series_from_records():
    records = [
        sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00"),
        sample("moonraker", "bed_temp_c", 25.0, "C", ts="2026-01-01T00:01:00+00:00"),
        event("network", "wifi_reconnect", ts="2026-01-01T00:02:00+00:00"),
    ]
    series, events = series_from_records(records)
    assert "gateway.soc_temp_c" in series
    assert series["gateway.soc_temp_c"][0][0] == datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert events[0][2] == "wifi_reconnect"
