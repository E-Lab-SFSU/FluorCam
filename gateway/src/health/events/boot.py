"""Gateway boot / reset detection via boot_id + persisted state."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List, Mapping, MutableMapping, Optional, Tuple

from health.schema import event, utc_now_iso

BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")


def read_boot_id(path: Path = BOOT_ID_PATH) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(path: Path, state: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def classify_reboot(
    previous_boot_id: Optional[str],
    current_boot_id: str,
    *,
    previous_clean_shutdown: Optional[bool] = None,
) -> Optional[str]:
    """Return event_kind or None if same boot."""
    if previous_boot_id is None:
        return "boot"
    if previous_boot_id == current_boot_id:
        return None
    if previous_clean_shutdown is False:
        return "power_loss_suspected"
    if previous_clean_shutdown is True:
        return "soft_reset"
    # Unknown prior shutdown cleanliness → soft_reset as default label
    return "soft_reset"


def detect_boot_events(
    state_path: Path,
    *,
    boot_id_path: Path = BOOT_ID_PATH,
    now_iso: Optional[str] = None,
) -> Tuple[List[dict[str, Any]], dict[str, Any]]:
    """Compare persisted boot_id; update state. Returns (events, new_state)."""
    current = read_boot_id(boot_id_path)
    state: MutableMapping[str, Any] = dict(load_state(state_path))
    ts = now_iso or utc_now_iso()
    records: List[dict[str, Any]] = []

    if current is None:
        records.append(
            event(
                "gateway",
                "sensor_unavailable",
                severity="warning",
                detail={"metric": "boot_id", "reason": "unreadable"},
                ts=ts,
            )
        )
        state["last_seen_ts"] = ts
        return records, dict(state)

    previous = state.get("boot_id")
    kind = classify_reboot(
        previous if isinstance(previous, str) else None,
        current,
        previous_clean_shutdown=state.get("clean_shutdown"),
    )
    if kind is not None:
        records.append(
            event(
                "gateway",
                kind,
                severity="info" if kind == "boot" else "warning",
                detail={
                    "boot_id": current,
                    "previous_boot_id": previous,
                    "previous_clean_shutdown": state.get("clean_shutdown"),
                },
                ts=ts,
            )
        )

    # Gap detection: long silence since last_seen
    last_seen = state.get("last_seen_ts")
    state["boot_id"] = current
    state["last_seen_ts"] = ts
    # Mark unclean until an orderly collector stop sets clean_shutdown True
    if kind is not None:
        state["clean_shutdown"] = False

    if isinstance(last_seen, str) and kind is None:
        # optional: could compute gap; keep state only for now
        pass

    return records, dict(state)


def mark_clean_shutdown(state_path: Path) -> None:
    state = load_state(state_path)
    state["clean_shutdown"] = True
    state["last_seen_ts"] = utc_now_iso()
    save_state(state_path, state)
