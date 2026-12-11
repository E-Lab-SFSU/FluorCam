"""Pre-deploy sensor validation on the gateway Pi (no JSONL write)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence

from health.config import HealthConfig
from health.events.boot import read_boot_id
from health.probes.camera import probe_camera
from health.probes.moonraker import probe_moonraker
from health.probes.network import probe_network
from health.probes.pi_thermal import probe_pi_thermal
from health.probes.spi_xi_host import probe_spi_xi_host


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # pass | fail | warn | skip
    detail: str
    required: bool = True

    @property
    def ok_for_deploy(self) -> bool:
        if self.status == "fail" and self.required:
            return False
        return True


def _samples(records: Sequence[Dict[str, Any]], source: str, metric: str) -> List[Dict[str, Any]]:
    return [
        r
        for r in records
        if r.get("kind") == "sample" and r.get("source") == source and r.get("metric") == metric
    ]


def _events(records: Sequence[Dict[str, Any]], source: str, event_kind: str) -> List[Dict[str, Any]]:
    return [
        r
        for r in records
        if r.get("kind") == "event" and r.get("source") == source and r.get("event_kind") == event_kind
    ]


def check_boot_id() -> CheckResult:
    boot = read_boot_id()
    if boot:
        return CheckResult("boot_id", "pass", f"boot_id={boot}", required=True)
    return CheckResult("boot_id", "fail", "cannot read /proc/sys/kernel/random/boot_id", required=True)


def check_gateway_temp(
    *,
    probe: Callable[[], List[Dict[str, Any]]] = probe_pi_thermal,
) -> CheckResult:
    recs = probe()
    temps = _samples(recs, "gateway", "soc_temp_c")
    if temps:
        return CheckResult("gateway_temp", "pass", f"soc_temp_c={temps[0]['value']} C", required=True)
    return CheckResult("gateway_temp", "fail", "no soc_temp_c sample (vcgencmd/thermal zone)", required=True)


def check_gantry_link(
    cfg: HealthConfig,
    *,
    probe: Optional[Callable[..., List[Dict[str, Any]]]] = None,
) -> CheckResult:
    probe = probe or probe_network
    recs = probe(cfg.gantry_host, campus_ping_target="")
    ups = _samples(recs, "network", "gantry_up")
    if ups and float(ups[0]["value"]) == 1.0:
        rtt = _samples(recs, "network", "gantry_ping_rtt_ms")
        extra = f" rtt_ms={rtt[0]['value']}" if rtt else ""
        return CheckResult("gantry_link", "pass", f"host={cfg.gantry_host}{extra}", required=True)
    return CheckResult(
        "gantry_link",
        "fail",
        f"cannot reach gantry {cfg.gantry_host} (ICMP/TCP :7125)",
        required=True,
    )


def check_moonraker_heaters(
    cfg: HealthConfig,
    *,
    probe: Optional[Callable[..., List[Dict[str, Any]]]] = None,
) -> CheckResult:
    probe = probe or probe_moonraker
    recs = probe(cfg.moonraker_url, timeout_s=cfg.sample_timeout_s)
    if _events(recs, "moonraker", "unreachable"):
        return CheckResult(
            "moonraker_heaters",
            "fail",
            f"Moonraker unreachable at {cfg.moonraker_url}",
            required=True,
        )
    bed = _samples(recs, "moonraker", "bed_temp_c")
    ext = _samples(recs, "moonraker", "extruder_temp_c")
    if not bed and not ext:
        return CheckResult(
            "moonraker_heaters",
            "fail",
            "no extruder/heater_bed temperatures in Moonraker response",
            required=True,
        )
    parts = []
    if ext:
        parts.append(f"extruder={ext[0]['value']} C")
    if bed:
        parts.append(f"bed={bed[0]['value']} C")
    return CheckResult("moonraker_heaters", "pass", ", ".join(parts), required=True)


def check_camera_usb(
    *,
    require_present: bool = False,
    probe: Optional[Callable[..., List[Dict[str, Any]]]] = None,
) -> CheckResult:
    probe = probe or (lambda: probe_camera(enable_sdk_temp=False))
    recs = probe()
    present = _samples(recs, "camera", "usb_present")
    if present and float(present[0]["value"]) == 1.0:
        return CheckResult("camera_usb", "pass", "Player One USB present", required=require_present)
    status = "fail" if require_present else "warn"
    return CheckResult(
        "camera_usb",
        status,
        "camera USB not seen (lsusb a0a0:5855)",
        required=require_present,
    )


def check_spi_xi_host(cfg: HealthConfig) -> CheckResult:
    if not cfg.enable_spi_xi_host:
        return CheckResult(
            "spi_xi_host",
            "skip",
            "disabled (set FLUORCAM_ENABLE_SPI_XI_HOST=1 to require)",
            required=False,
        )
    recs = probe_spi_xi_host(
        cfg.gantry_host,
        cfg.spi_xi_ssh_user,
        enabled=True,
        timeout_s=cfg.sample_timeout_s,
    )
    temps = _samples(recs, "spi_xi_host", "host_temp_c")
    if temps:
        return CheckResult("spi_xi_host", "pass", f"host_temp_c={temps[0]['value']} C", required=True)
    return CheckResult("spi_xi_host", "fail", "SPI-XI host thermal read failed", required=True)


def check_campus_ping(cfg: HealthConfig) -> CheckResult:
    if not cfg.campus_ping_target:
        return CheckResult("campus_ping", "skip", "FLUORCAM_CAMPUS_PING unset", required=False)
    recs = probe_network(cfg.gantry_host, campus_ping_target=cfg.campus_ping_target)
    ok = _samples(recs, "network", "campus_ping_ok")
    if ok and float(ok[0]["value"]) == 1.0:
        return CheckResult(
            "campus_ping",
            "pass",
            f"target={cfg.campus_ping_target}",
            required=False,
        )
    return CheckResult(
        "campus_ping",
        "warn",
        f"campus ping failed ({cfg.campus_ping_target})",
        required=False,
    )


def run_validation(
    cfg: Optional[HealthConfig] = None,
    *,
    require_camera: bool = False,
) -> List[CheckResult]:
    cfg = cfg or HealthConfig.from_env()
    return [
        check_boot_id(),
        check_gateway_temp(),
        check_gantry_link(cfg),
        check_moonraker_heaters(cfg),
        check_camera_usb(require_present=require_camera),
        check_spi_xi_host(cfg),
        check_campus_ping(cfg),
    ]


def format_report(results: Sequence[CheckResult]) -> str:
    lines = ["FluorCam health sensor validation (gateway)", ""]
    width = max(len(r.name) for r in results)
    for r in results:
        req = "required" if r.required else "optional"
        lines.append(f"  {r.name:<{width}}  {r.status.upper():<4}  [{req}]  {r.detail}")
    failed = [r for r in results if not r.ok_for_deploy]
    lines.append("")
    if failed:
        lines.append(f"RESULT: FAIL ({len(failed)} required check(s) failed) — do not deploy collector yet")
    else:
        warns = [r for r in results if r.status == "warn"]
        if warns:
            lines.append(f"RESULT: PASS with {len(warns)} warning(s) — safe to deploy")
        else:
            lines.append("RESULT: PASS — safe to deploy")
    return "\n".join(lines) + "\n"


def validate_exit_code(results: Sequence[CheckResult]) -> int:
    return 0 if all(r.ok_for_deploy for r in results) else 1
