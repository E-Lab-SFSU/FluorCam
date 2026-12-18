import json
import subprocess
from pathlib import Path

from health.config import HealthConfig
from health.dashboard import render_html, write_dashboard
from health.jsonl import append_records
from health.probes.spi_xi_host import parse_remote_temp_millic, probe_spi_xi_host
from health.schema import event, sample
from health.sync import prepare_bundle


def test_parse_remote_temp():
    assert parse_remote_temp_millic("45123\n") == 45.123


def test_spi_xi_disabled():
    assert probe_spi_xi_host(enabled=False) == []


def test_spi_xi_ssh_ok():
    def runner(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout="40111\n", stderr="")

    recs = probe_spi_xi_host(enabled=True, runner=runner)
    assert recs[0]["metric"] == "host_temp_c"
    assert recs[0]["value"] == 40.111


def test_prepare_bundle(tmp_path: Path):
    data = tmp_path / "live"
    data.mkdir()
    jsonl = data / "health.jsonl"
    append_records(
        jsonl,
        [
            sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00"),
            event("gateway", "boot", ts="2026-01-01T00:00:01+00:00"),
        ],
    )
    cfg = HealthConfig(
        data_dir=data,
        jsonl_path=jsonl,
        state_path=data / "state.json",
        moonraker_url="http://192.168.50.1:7125",
        gantry_host="192.168.50.1",
        campus_ping_target="",
        enable_spi_xi_host=False,
        enable_camera_sdk_temp=False,
        spi_xi_ssh_user="sovol",
        sample_timeout_s=5.0,
    )
    runs = tmp_path / "data" / "campaigns" / "health-logging" / "runs"
    dest = prepare_bundle(cfg, out_root=runs, skip_plot=True)
    assert (dest / "health.jsonl").is_file()
    assert (dest / "SUMMARY.md").is_file()
    assert (dest / "manifest.json").is_file()
    assert (dest / "PUBLISH.md").is_file()
    assert not (dest / "README_TEAMS.txt").exists()
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["campaign"] == "health-logging"
    assert manifest["git_policy"] == "small_text_and_metadata"
    assert manifest["schema"] == "fluorcam.data.run.v1"
    assert any(f["path"] == "health.jsonl" for f in manifest["files"])


def test_dashboard_html():
    records = [
        sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00"),
        event("network", "wifi_reconnect", ts="2026-01-01T00:00:01+00:00"),
    ]
    html = render_html(records)
    assert "soc_temp_c" in html
    assert "wifi_reconnect" in html
    assert "data/campaigns/health-logging/runs/" in html


def test_write_dashboard(tmp_path: Path):
    data = tmp_path / "data"
    data.mkdir()
    jsonl = data / "health.jsonl"
    append_records(jsonl, [sample("gateway", "soc_temp_c", 41.0, "C", ts="2026-01-01T00:00:00+00:00")])
    cfg = HealthConfig(
        data_dir=data,
        jsonl_path=jsonl,
        state_path=data / "state.json",
        moonraker_url="http://x",
        gantry_host="x",
        campus_ping_target="",
        enable_spi_xi_host=False,
        enable_camera_sdk_temp=False,
        spi_xi_ssh_user="sovol",
        sample_timeout_s=5.0,
    )
    out = write_dashboard(cfg, output=data / "dashboard.html")
    assert out.is_file()
    assert "FluorCam health" in out.read_text(encoding="utf-8")


def _cfg(data: Path, jsonl: Path) -> HealthConfig:
    return HealthConfig(
        data_dir=data,
        jsonl_path=jsonl,
        state_path=data / "state.json",
        moonraker_url="http://192.168.50.1:7125",
        gantry_host="192.168.50.1",
        campus_ping_target="",
        enable_spi_xi_host=False,
        enable_camera_sdk_temp=False,
        spi_xi_ssh_user="sovol",
        sample_timeout_s=5.0,
    )


def test_prepare_bundle_since_last(tmp_path: Path):
    data = tmp_path / "live"
    data.mkdir()
    jsonl = data / "health.jsonl"
    append_records(
        jsonl,
        [
            sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00"),
            sample("gateway", "soc_temp_c", 41.0, "C", ts="2026-01-01T00:01:00+00:00"),
            sample("gateway", "soc_temp_c", 42.0, "C", ts="2026-01-01T00:02:00+00:00"),
        ],
    )
    runs = tmp_path / "runs"
    prev = runs / "2000-01-01-0000"
    prev.mkdir(parents=True)
    (prev / "health.jsonl").write_text(jsonl.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")

    dest = prepare_bundle(_cfg(data, jsonl), out_root=runs, skip_plot=True, since_last=True)
    assert dest is not None
    lines = (dest / "health.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["value"] for l in lines] == [41.0, 42.0]
    manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["since_ts"] == "2026-01-01T00:00:00+00:00"


def test_prepare_bundle_since_last_nothing_new(tmp_path: Path):
    data = tmp_path / "live"
    data.mkdir()
    jsonl = data / "health.jsonl"
    append_records(jsonl, [sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00")])
    runs = tmp_path / "runs"
    prev = runs / "2000-01-01-0000"
    prev.mkdir(parents=True)
    (prev / "health.jsonl").write_text(jsonl.read_text(encoding="utf-8"), encoding="utf-8")

    assert prepare_bundle(_cfg(data, jsonl), out_root=runs, skip_plot=True, since_last=True) is None
    assert sorted(p.name for p in runs.iterdir()) == ["2000-01-01-0000"]


def test_prepare_bundle_since_last_same_minute_keeps_run(tmp_path: Path):
    data = tmp_path / "live"
    data.mkdir()
    jsonl = data / "health.jsonl"
    append_records(jsonl, [sample("gateway", "soc_temp_c", 40.0, "C", ts="2026-01-01T00:00:00+00:00")])
    runs = tmp_path / "runs"
    cfg = _cfg(data, jsonl)
    first = prepare_bundle(cfg, out_root=runs, skip_plot=True, since_last=True)
    assert first is not None
    before = (first / "health.jsonl").read_text(encoding="utf-8")
    assert prepare_bundle(cfg, out_root=runs, skip_plot=True, since_last=True) is None
    assert (first / "health.jsonl").read_text(encoding="utf-8") == before
