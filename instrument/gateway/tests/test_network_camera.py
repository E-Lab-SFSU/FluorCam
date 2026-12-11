import subprocess

from health.probes.camera import lsusb_has_camera, probe_camera
from health.probes.network import ping_rtt_ms, probe_network


def test_ping_rtt_parse():
    def runner(cmd, **kwargs):
        out = "rtt min/avg/max/mdev = 0.100/1.250/2.000/0.050 ms\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    assert ping_rtt_ms("192.168.50.1", runner=runner) == 1.25


def test_probe_network_down():
    def runner(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="")

    recs = probe_network("192.168.50.1", runner=runner, use_tcp_fallback=False)
    assert any(r.get("event_kind") == "gantry_link_down" for r in recs)
    ups = [r for r in recs if r.get("metric") == "gantry_up"]
    assert ups and ups[0]["value"] == 0.0


def test_probe_network_up():
    def runner(cmd, **kwargs):
        out = "rtt min/avg/max/mdev = 0.1/0.5/1.0/0.1 ms\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    recs = probe_network("192.168.50.1", runner=runner)
    assert any(r.get("metric") == "gantry_ping_rtt_ms" for r in recs)


def test_lsusb_camera():
    assert lsusb_has_camera("Bus 002 Device 002: ID a0a0:5855 Player One")
    assert not lsusb_has_camera("Bus 001 Device 001: ID 1d6b:0002 Linux")


def test_probe_camera_present():
    def runner(cmd, **kwargs):
        return subprocess.CompletedProcess(
            cmd, 0, stdout="Bus 002 Device 002: ID a0a0:5855 Player One\n", stderr=""
        )

    recs = probe_camera(runner=runner)
    assert any(r.get("metric") == "usb_present" and r["value"] == 1.0 for r in recs)


def test_probe_camera_sdk_flag():
    def runner(cmd, **kwargs):
        return subprocess.CompletedProcess(
            cmd, 0, stdout="Bus 002 Device 002: ID a0a0:5855 Player One\n", stderr=""
        )

    recs = probe_camera(enable_sdk_temp=True, runner=runner, sdk_temp_reader=lambda: 12.5)
    assert any(r.get("metric") == "sensor_temp_c" and r["value"] == 12.5 for r in recs)
