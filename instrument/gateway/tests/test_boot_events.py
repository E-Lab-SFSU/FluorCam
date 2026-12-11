from pathlib import Path

from health.events.boot import classify_reboot, detect_boot_events, save_state
from health.events.moonraker_state import detect_moonraker_state_change


def test_classify_reboot():
    assert classify_reboot(None, "aaa") == "boot"
    assert classify_reboot("aaa", "aaa") is None
    assert classify_reboot("aaa", "bbb", previous_clean_shutdown=True) == "soft_reset"
    assert classify_reboot("aaa", "bbb", previous_clean_shutdown=False) == "power_loss_suspected"


def test_detect_boot_first_and_change(tmp_path: Path):
    boot = tmp_path / "boot_id"
    state = tmp_path / "state.json"
    boot.write_text("id-one\n", encoding="utf-8")

    ev1, st1 = detect_boot_events(state, boot_id_path=boot, now_iso="2026-01-01T00:00:00+00:00")
    assert ev1[0]["event_kind"] == "boot"
    save_state(state, st1)

    ev2, st2 = detect_boot_events(state, boot_id_path=boot, now_iso="2026-01-01T00:01:00+00:00")
    assert ev2 == []
    assert st2["boot_id"] == "id-one"

    boot.write_text("id-two\n", encoding="utf-8")
    st2["clean_shutdown"] = True
    save_state(state, st2)
    ev3, _ = detect_boot_events(state, boot_id_path=boot, now_iso="2026-01-01T00:02:00+00:00")
    assert ev3[0]["event_kind"] == "soft_reset"


def test_moonraker_state_change():
    state = {"klipper_state": "ready"}
    records = [
        {
            "kind": "sample",
            "source": "moonraker",
            "metric": "klipper_state_code",
            "value": 0.0,
            "unit": "enum",
            "tags": {"state": "shutdown"},
            "ts": "t",
        }
    ]
    ev, new_state = detect_moonraker_state_change(records, state)
    assert ev[0]["event_kind"] == "klipper_state_change"
    assert new_state["klipper_state"] == "shutdown"
