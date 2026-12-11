import json

from health.probes.moonraker import parse_heater_temps, parse_printer_state, probe_moonraker


FIXTURE_OBJECTS = {
    "result": {
        "status": {
            "extruder": {"temperature": 23.5, "target": 0},
            "heater_bed": {"temperature": 24.1, "target": 0},
        }
    }
}

FIXTURE_INFO = {"result": {"state": "ready", "state_message": "Printer is ready"}}


def test_parse_heater_temps():
    temps = parse_heater_temps(FIXTURE_OBJECTS)
    assert temps["extruder"] == 23.5
    assert temps["heater_bed"] == 24.1


def test_parse_printer_state():
    assert parse_printer_state(FIXTURE_INFO) == "ready"


def test_probe_moonraker_ok():
    def fetch(url, timeout_s):
        if "objects/query" in url:
            return FIXTURE_OBJECTS
        if "printer/info" in url:
            return FIXTURE_INFO
        raise AssertionError(url)

    recs = probe_moonraker(fetch=fetch)
    metrics = {r["metric"]: r["value"] for r in recs if r["kind"] == "sample"}
    assert metrics["extruder_temp_c"] == 23.5
    assert metrics["bed_temp_c"] == 24.1
    assert metrics["klipper_state_code"] == 1.0


def test_probe_moonraker_unreachable():
    def fetch(url, timeout_s):
        raise TimeoutError("down")

    recs = probe_moonraker(fetch=fetch)
    assert any(r.get("event_kind") == "unreachable" for r in recs)


def test_fixture_json_roundtrip():
    # ensure fixtures stay valid JSON serializable
    assert json.loads(json.dumps(FIXTURE_OBJECTS))["result"]["status"]["extruder"]["temperature"] == 23.5
