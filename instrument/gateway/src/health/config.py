"""Environment-driven health collector config."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from health.paths import default_jsonl_path, default_live_dir


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class HealthConfig:
    data_dir: Path
    jsonl_path: Path
    state_path: Path
    moonraker_url: str
    gantry_host: str
    campus_ping_target: str
    enable_spi_xi_host: bool
    enable_camera_sdk_temp: bool
    spi_xi_ssh_user: str
    sample_timeout_s: float

    @classmethod
    def from_env(cls) -> "HealthConfig":
        if "FLUORCAM_HEALTH_DIR" in os.environ:
            data_dir = Path(os.environ["FLUORCAM_HEALTH_DIR"]).expanduser()
        else:
            data_dir = default_live_dir()
        if "FLUORCAM_HEALTH_JSONL" in os.environ:
            jsonl = Path(os.environ["FLUORCAM_HEALTH_JSONL"]).expanduser()
        else:
            jsonl = data_dir / "health.jsonl" if "FLUORCAM_HEALTH_DIR" in os.environ else default_jsonl_path()
        return cls(
            data_dir=data_dir,
            jsonl_path=jsonl,
            state_path=Path(
                os.environ.get("FLUORCAM_HEALTH_STATE", str(data_dir / "state.json"))
            ).expanduser(),
            moonraker_url=os.environ.get("FLUORCAM_MOONRAKER_URL", "http://192.168.50.1:7125").rstrip("/"),
            gantry_host=os.environ.get("FLUORCAM_GANTRY_HOST", "192.168.50.1"),
            campus_ping_target=os.environ.get("FLUORCAM_CAMPUS_PING", ""),
            enable_spi_xi_host=_env_bool("FLUORCAM_ENABLE_SPI_XI_HOST", False),
            enable_camera_sdk_temp=_env_bool("FLUORCAM_ENABLE_CAMERA_SDK_TEMP", False),
            spi_xi_ssh_user=os.environ.get("FLUORCAM_SPI_XI_SSH_USER", "sovol"),
            sample_timeout_s=float(os.environ.get("FLUORCAM_SAMPLE_TIMEOUT_S", "5")),
        )
