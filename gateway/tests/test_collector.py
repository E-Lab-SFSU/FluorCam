from pathlib import Path
from unittest import mock

from health.collector import collect_once
from health.config import HealthConfig
from health.schema import sample


def test_collect_once_writes_jsonl(tmp_path: Path):
    cfg = HealthConfig(
        data_dir=tmp_path,
        jsonl_path=tmp_path / "health.jsonl",
        state_path=tmp_path / "state.json",
        moonraker_url="http://192.168.50.1:7125",
        gantry_host="192.168.50.1",
        campus_ping_target="",
        enable_spi_xi_host=False,
        enable_camera_sdk_temp=False,
        spi_xi_ssh_user="sovol",
        sample_timeout_s=5.0,
    )
    boot = tmp_path / "boot_id"
    boot.write_text("boot-xyz\n", encoding="utf-8")

    with mock.patch("health.collector.detect_boot_events") as boot_ev, mock.patch(
        "health.collector.probe_pi_thermal", return_value=[sample("gateway", "soc_temp_c", 40.0, "C")]
    ), mock.patch("health.collector.probe_network", return_value=[]), mock.patch(
        "health.collector.probe_moonraker", return_value=[]
    ), mock.patch(
        "health.collector.detect_moonraker_state_change", return_value=([], {})
    ), mock.patch(
        "health.collector.probe_spi_xi_host", return_value=[]
    ), mock.patch(
        "health.collector.probe_camera", return_value=[]
    ), mock.patch(
        "health.collector.save_state"
    ):
        boot_ev.return_value = ([], {"boot_id": "boot-xyz"})
        n = collect_once(cfg)

    assert n >= 1
    text = cfg.jsonl_path.read_text(encoding="utf-8")
    assert "soc_temp_c" in text
    assert "sample_cycle" in text
