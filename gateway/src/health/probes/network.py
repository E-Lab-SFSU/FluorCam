"""Network health probes (gantry link and optional campus ping)."""

from __future__ import annotations

import subprocess
import time
from typing import Any, Callable, List, Optional

from health.schema import event, sample

Runner = Callable[..., subprocess.CompletedProcess]


def ping_rtt_ms(
    host: str,
    *,
    count: int = 3,
    timeout_s: int = 2,
    runner: Runner = subprocess.run,
) -> Optional[float]:
    try:
        proc = runner(
            ["ping", "-c", str(count), "-W", str(timeout_s), host],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s * count + 5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    # Linux: rtt min/avg/max/mdev = 0.123/0.456/...
    for line in (proc.stdout or "").splitlines():
        if "rtt" in line or "round-trip" in line:
            try:
                stats = line.split("=")[-1].strip().split("/")[1]
                return float(stats)
            except (IndexError, ValueError):
                continue
    return 0.0


def tcp_connect_ms(
    host: str,
    port: int = 7125,
    *,
    timeout_s: float = 3.0,
) -> Optional[float]:
    import socket

    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return (time.monotonic() - start) * 1000.0
    except OSError:
        return None


def probe_network(
    gantry_host: str = "192.168.50.1",
    *,
    campus_ping_target: str = "",
    runner: Runner = subprocess.run,
    use_tcp_fallback: bool = True,
) -> List[dict[str, Any]]:
    records: List[dict[str, Any]] = []

    rtt = ping_rtt_ms(gantry_host, runner=runner)
    if rtt is None and use_tcp_fallback:
        rtt = tcp_connect_ms(gantry_host)
        via = "tcp_7125"
    else:
        via = "icmp"

    if rtt is None:
        records.append(
            event(
                "network",
                "gantry_link_down",
                severity="error",
                detail={"host": gantry_host},
            )
        )
        records.append(sample("network", "gantry_up", 0.0, "bool"))
    else:
        records.append(sample("network", "gantry_ping_rtt_ms", rtt, "ms", tags={"via": via}))
        records.append(sample("network", "gantry_up", 1.0, "bool"))

    if campus_ping_target:
        campus = ping_rtt_ms(campus_ping_target, runner=runner)
        if campus is None:
            records.append(sample("network", "campus_ping_ok", 0.0, "bool", tags={"target": campus_ping_target}))
        else:
            records.append(sample("network", "campus_ping_ok", 1.0, "bool", tags={"target": campus_ping_target}))
            records.append(
                sample("network", "campus_ping_rtt_ms", campus, "ms", tags={"target": campus_ping_target})
            )

    return records
