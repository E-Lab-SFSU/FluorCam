"""Moonraker / Klipper heater and state probes."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, List, Mapping, Optional

from health.schema import event, sample

Fetcher = Callable[[str, float], Mapping[str, Any]]


def default_fetch(url: str, timeout_s: float) -> Mapping[str, Any]:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_heater_temps(payload: Mapping[str, Any]) -> Dict[str, float]:
    status = payload.get("result", {}).get("status", {})
    out: Dict[str, float] = {}
    for name in ("extruder", "heater_bed"):
        obj = status.get(name)
        if isinstance(obj, Mapping) and "temperature" in obj:
            out[name] = float(obj["temperature"])
    return out


def parse_printer_state(payload: Mapping[str, Any]) -> Optional[str]:
    result = payload.get("result", {})
    if isinstance(result, Mapping):
        state = result.get("state")
        if isinstance(state, str):
            return state
    return None


def probe_moonraker(
    base_url: str = "http://192.168.50.1:7125",
    *,
    timeout_s: float = 5.0,
    fetch: Fetcher = default_fetch,
) -> List[dict[str, Any]]:
    records: List[dict[str, Any]] = []
    base = base_url.rstrip("/")
    try:
        objs = fetch(f"{base}/printer/objects/query?extruder&heater_bed", timeout_s)
        temps = parse_heater_temps(objs)
        if not temps:
            records.append(
                event(
                    "moonraker",
                    "sensor_unavailable",
                    severity="warning",
                    detail={"reason": "no_heater_temps_in_response"},
                )
            )
        else:
            for name, temp in temps.items():
                metric = "extruder_temp_c" if name == "extruder" else "bed_temp_c"
                records.append(sample("moonraker", metric, temp, "C", tags={"object": name}))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
        records.append(
            event(
                "moonraker",
                "unreachable",
                severity="error",
                detail={"phase": "objects_query", "error": str(exc)},
            )
        )
        return records

    try:
        info = fetch(f"{base}/printer/info", timeout_s)
        state = parse_printer_state(info)
        if state is not None:
            # Stable numeric map for plotting; unknown states → -1.
            state_code = {
                "ready": 1.0,
                "startup": 0.5,
                "shutdown": 0.0,
                "error": -1.0,
            }.get(state.lower(), -1.0)
            records.append(
                sample("moonraker", "klipper_state_code", state_code, "enum", tags={"state": state})
            )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
        records.append(
            event(
                "moonraker",
                "unreachable",
                severity="warning",
                detail={"phase": "printer_info", "error": str(exc)},
            )
        )

    return records
