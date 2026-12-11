from pathlib import Path

from health.config import HealthConfig
from health.schema import event, sample
from health.validate import (
    check_camera_usb,
    check_gantry_link,
    check_gateway_temp,
    check_moonraker_heaters,
    format_report,
    validate_exit_code,
)


def _cfg() -> HealthConfig:
    return HealthConfig(
        data_dir=Path("/tmp"),
        jsonl_path=Path("/tmp/x.jsonl"),
        state_path=Path("/tmp/s.json"),
        moonraker_url="http://192.168.50.1:7125",
        gantry_host="192.168.50.1",
        campus_ping_target="",
        enable_spi_xi_host=False,
        enable_camera_sdk_temp=False,
        spi_xi_ssh_user="sovol",
        sample_timeout_s=5.0,
    )


def test_gateway_temp_pass():
    r = check_gateway_temp(probe=lambda: [sample("gateway", "soc_temp_c", 50.0, "C")])
    assert r.status == "pass"


def test_gateway_temp_fail():
    r = check_gateway_temp(probe=lambda: [])
    assert r.status == "fail"
    assert not r.ok_for_deploy


def test_gantry_link_pass():
    r = check_gantry_link(
        _cfg(),
        probe=lambda host, campus_ping_target="": [
            sample("network", "gantry_up", 1.0, "bool"),
            sample("network", "gantry_ping_rtt_ms", 1.2, "ms"),
        ],
    )
    assert r.status == "pass"


def test_gantry_link_fail():
    r = check_gantry_link(
        _cfg(),
        probe=lambda host, campus_ping_target="": [sample("network", "gantry_up", 0.0, "bool")],
    )
    assert r.status == "fail"


def test_moonraker_pass():
    r = check_moonraker_heaters(
        _cfg(),
        probe=lambda url, timeout_s=5: [
            sample("moonraker", "extruder_temp_c", 23.0, "C"),
            sample("moonraker", "bed_temp_c", 24.0, "C"),
        ],
    )
    assert r.status == "pass"
    assert "extruder" in r.detail


def test_moonraker_unreachable():
    r = check_moonraker_heaters(
        _cfg(),
        probe=lambda url, timeout_s=5: [event("moonraker", "unreachable", severity="error")],
    )
    assert r.status == "fail"


def test_camera_warn_vs_require():
    absent = lambda: [sample("camera", "usb_present", 0.0, "bool")]
    assert check_camera_usb(probe=absent).status == "warn"
    assert check_camera_usb(require_present=True, probe=absent).status == "fail"


def test_report_and_exit():
    results = [
        check_gateway_temp(probe=lambda: [sample("gateway", "soc_temp_c", 40.0, "C")]),
        check_gantry_link(
            _cfg(),
            probe=lambda host, campus_ping_target="": [sample("network", "gantry_up", 0.0, "bool")],
        ),
    ]
    text = format_report(results)
    assert "FAIL" in text
    assert validate_exit_code(results) == 1
