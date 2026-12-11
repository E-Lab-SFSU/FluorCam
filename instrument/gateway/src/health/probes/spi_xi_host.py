"""Optional SPI-XI host thermal via SSH."""

from __future__ import annotations

import subprocess
from typing import Any, Callable, List

from health.schema import event, sample

Runner = Callable[..., subprocess.CompletedProcess]

REMOTE_CMD = "cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo MISSING"


def parse_remote_temp_millic(text: str) -> float:
    raw = text.strip().splitlines()[-1].strip()
    if raw == "MISSING" or not raw:
        raise ValueError("thermal zone missing on SPI-XI")
    return int(raw) / 1000.0


def probe_spi_xi_host(
    host: str = "192.168.50.1",
    user: str = "sovol",
    *,
    enabled: bool = False,
    timeout_s: float = 5.0,
    runner: Runner = subprocess.run,
) -> List[dict[str, Any]]:
    if not enabled:
        return []

    target = f"{user}@{host}"
    try:
        proc = runner(
            [
                "ssh",
                "-o",
                "BatchMode=yes",
                "-o",
                "ConnectTimeout=3",
                "-o",
                "StrictHostKeyChecking=accept-new",
                target,
                REMOTE_CMD,
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return [
            event(
                "spi_xi_host",
                "sensor_unavailable",
                severity="warning",
                detail={"reason": "ssh_failed", "error": str(exc)},
            )
        ]

    if proc.returncode != 0:
        return [
            event(
                "spi_xi_host",
                "sensor_unavailable",
                severity="warning",
                detail={"reason": "ssh_nonzero", "stderr": (proc.stderr or "")[:200]},
            )
        ]

    try:
        temp = parse_remote_temp_millic(proc.stdout or "")
    except ValueError as exc:
        return [
            event(
                "spi_xi_host",
                "sensor_unavailable",
                severity="warning",
                detail={"reason": str(exc)},
            )
        ]

    return [sample("spi_xi_host", "host_temp_c", temp, "C")]
