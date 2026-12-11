"""Optional live bench tests. Run on the gateway: pytest -m live"""

from __future__ import annotations

import os

import pytest

from health.probes.moonraker import probe_moonraker
from health.probes.network import probe_network
from health.probes.pi_thermal import probe_pi_thermal

pytestmark = pytest.mark.live


def test_live_pi_thermal():
    if not os.path.exists("/sys/class/thermal") and not os.path.exists("/usr/bin/vcgencmd"):
        pytest.skip("not a Pi-like host")
    recs = probe_pi_thermal()
    assert any(r.get("metric") == "soc_temp_c" for r in recs)


def test_live_gantry_network():
    host = os.environ.get("FLUORCAM_GANTRY_HOST", "192.168.50.1")
    recs = probe_network(host)
    # Soft assert: either up sample or down event
    assert recs


def test_live_moonraker():
    url = os.environ.get("FLUORCAM_MOONRAKER_URL", "http://192.168.50.1:7125")
    recs = probe_moonraker(url)
    assert recs
