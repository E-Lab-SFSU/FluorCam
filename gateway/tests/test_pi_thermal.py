import subprocess
from pathlib import Path

from health.probes.pi_thermal import parse_measure_temp, parse_throttled, probe_pi_thermal, read_thermal_zone_c


def test_parse_measure_temp():
    assert parse_measure_temp("temp=52.3'C") == 52.3


def test_parse_throttled():
    assert parse_throttled("throttled=0x0") == 0
    assert parse_throttled("throttled=0x50000") == 0x50000


def test_read_thermal_zone(tmp_path: Path):
    p = tmp_path / "temp"
    p.write_text("51234\n", encoding="utf-8")
    assert read_thermal_zone_c(p) == 51.234


def test_probe_pi_thermal_with_fake_vcgencmd(tmp_path: Path):
    def runner(cmd, **kwargs):
        if cmd[1] == "measure_temp":
            return subprocess.CompletedProcess(cmd, 0, stdout="temp=48.1'C\n", stderr="")
        if cmd[1] == "get_throttled":
            return subprocess.CompletedProcess(cmd, 0, stdout="throttled=0x0\n", stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="")

    zone = tmp_path / "missing"
    recs = probe_pi_thermal(runner=runner, thermal_zone=zone)
    metrics = {r.get("metric") for r in recs if r["kind"] == "sample"}
    assert "soc_temp_c" in metrics
    assert "throttled_bits" in metrics


def test_probe_throttled_event():
    def runner(cmd, **kwargs):
        if cmd[1] == "measure_temp":
            return subprocess.CompletedProcess(cmd, 0, stdout="temp=60.0'C\n", stderr="")
        if cmd[1] == "get_throttled":
            return subprocess.CompletedProcess(cmd, 0, stdout="throttled=0x50005\n", stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="")

    recs = probe_pi_thermal(runner=runner)
    kinds = {r.get("event_kind") for r in recs if r["kind"] == "event"}
    assert "throttled" in kinds
