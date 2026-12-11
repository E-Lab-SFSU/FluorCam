"""Gateway Raspberry Pi thermal / throttle probes."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Callable, List, Optional

from health.schema import event, sample

TEMP_RE = re.compile(r"temp=([0-9.]+)'C")
THROTTLED_RE = re.compile(r"throttled=(0x[0-9a-fA-F]+)")


def _run_vcgencmd(args: list[str], runner: Callable[..., subprocess.CompletedProcess]) -> Optional[str]:
    try:
        proc = runner(["vcgencmd", *args], check=False, capture_output=True, text=True, timeout=5)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    return (proc.stdout or "").strip()


def parse_measure_temp(text: str) -> float:
    match = TEMP_RE.search(text)
    if not match:
        raise ValueError(f"unrecognized measure_temp output: {text!r}")
    return float(match.group(1))


def parse_throttled(text: str) -> int:
    match = THROTTLED_RE.search(text)
    if not match:
        raise ValueError(f"unrecognized get_throttled output: {text!r}")
    return int(match.group(1), 16)


def read_thermal_zone_c(zone_path: Path = Path("/sys/class/thermal/thermal_zone0/temp")) -> Optional[float]:
    try:
        raw = zone_path.read_text(encoding="utf-8").strip()
        # milli-Celsius on Linux thermal zones
        return int(raw) / 1000.0
    except (OSError, ValueError):
        return None


def probe_pi_thermal(
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    thermal_zone: Path = Path("/sys/class/thermal/thermal_zone0/temp"),
) -> List[dict[str, Any]]:
    records: List[dict[str, Any]] = []

    out = _run_vcgencmd(["measure_temp"], runner)
    if out is not None:
        try:
            records.append(sample("gateway", "soc_temp_c", parse_measure_temp(out), "C"))
        except ValueError:
            records.append(
                event("gateway", "sensor_unavailable", severity="warning", detail={"metric": "soc_temp_c", "raw": out})
            )
    else:
        zone = read_thermal_zone_c(thermal_zone)
        if zone is not None:
            records.append(sample("gateway", "soc_temp_c", zone, "C", tags={"via": "thermal_zone0"}))
        else:
            records.append(
                event(
                    "gateway",
                    "sensor_unavailable",
                    severity="warning",
                    detail={"metric": "soc_temp_c", "reason": "vcgencmd_and_thermal_zone_missing"},
                )
            )

    thr = _run_vcgencmd(["get_throttled"], runner)
    if thr is not None:
        try:
            bits = parse_throttled(thr)
            records.append(sample("gateway", "throttled_bits", float(bits), "bitmask"))
            if bits & 0x50000 or bits & 0x5:
                records.append(
                    event(
                        "gateway",
                        "throttled",
                        severity="warning",
                        detail={"throttled_bits": bits, "raw": thr},
                    )
                )
        except ValueError:
            records.append(
                event("gateway", "sensor_unavailable", severity="warning", detail={"metric": "throttled", "raw": thr})
            )

    return records
