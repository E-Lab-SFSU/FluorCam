"""One-shot and orchestrated health collection."""

from __future__ import annotations

from typing import Any, List, Optional

from health.config import HealthConfig
from health.events.boot import detect_boot_events, mark_clean_shutdown, save_state
from health.events.moonraker_state import detect_moonraker_state_change
from health.jsonl import append_records
from health.probes.camera import probe_camera
from health.probes.moonraker import probe_moonraker
from health.probes.network import probe_network
from health.probes.pi_thermal import probe_pi_thermal
from health.probes.spi_xi_host import probe_spi_xi_host
from health.schema import event


def collect_records(cfg: HealthConfig) -> List[dict[str, Any]]:
    records: List[dict[str, Any]] = []

    boot_events, state = detect_boot_events(cfg.state_path)
    records.extend(boot_events)

    records.extend(probe_pi_thermal())
    records.extend(
        probe_network(
            cfg.gantry_host,
            campus_ping_target=cfg.campus_ping_target,
        )
    )
    moon = probe_moonraker(cfg.moonraker_url, timeout_s=cfg.sample_timeout_s)
    records.extend(moon)

    state_events, state = detect_moonraker_state_change(moon, state)
    records.extend(state_events)

    records.extend(
        probe_spi_xi_host(
            cfg.gantry_host,
            cfg.spi_xi_ssh_user,
            enabled=cfg.enable_spi_xi_host,
            timeout_s=cfg.sample_timeout_s,
        )
    )
    records.extend(probe_camera(enable_sdk_temp=cfg.enable_camera_sdk_temp))

    records.append(event("collector", "sample_cycle", severity="info", detail={"n_records": len(records)}))

    save_state(cfg.state_path, state)
    return records


def collect_once(cfg: Optional[HealthConfig] = None) -> int:
    cfg = cfg or HealthConfig.from_env()
    records = collect_records(cfg)
    return append_records(cfg.jsonl_path, records)


def shutdown_clean(cfg: Optional[HealthConfig] = None) -> None:
    cfg = cfg or HealthConfig.from_env()
    mark_clean_shutdown(cfg.state_path)
    append_records(
        cfg.jsonl_path,
        [event("collector", "collector_stop", severity="info", detail={"clean": True})],
    )
