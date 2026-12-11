"""Camera presence and optional SDK temperature probe."""

from __future__ import annotations

import subprocess
from typing import Any, Callable, List, Optional

from health.schema import event, sample

Runner = Callable[..., subprocess.CompletedProcess]

# Player One Uranus-M PRO observed USB ID
CAMERA_USB_ID = "a0a0:5855"


def lsusb_has_camera(
    text: str,
    usb_id: str = CAMERA_USB_ID,
) -> bool:
    needle = usb_id.lower()
    for line in text.lower().splitlines():
        if needle in line or "player one" in line:
            return True
    return False


def probe_camera(
    *,
    enable_sdk_temp: bool = False,
    runner: Runner = subprocess.run,
    sdk_temp_reader: Optional[Callable[[], Optional[float]]] = None,
) -> List[dict[str, Any]]:
    records: List[dict[str, Any]] = []
    try:
        proc = runner(["lsusb"], check=False, capture_output=True, text=True, timeout=5)
        out = proc.stdout or ""
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return [
            event(
                "camera",
                "sensor_unavailable",
                severity="warning",
                detail={"reason": "lsusb_failed", "error": str(exc)},
            )
        ]

    present = lsusb_has_camera(out)
    records.append(sample("camera", "usb_present", 1.0 if present else 0.0, "bool"))
    if not present:
        records.append(
            event(
                "camera",
                "usb_absent",
                severity="warning",
                detail={"usb_id": CAMERA_USB_ID},
            )
        )
        return records

    if not enable_sdk_temp:
        return records

    reader = sdk_temp_reader
    if reader is None:
        records.append(
            event(
                "camera",
                "sensor_unavailable",
                severity="info",
                detail={"metric": "sensor_temp_c", "reason": "sdk_not_wired"},
            )
        )
        return records

    try:
        temp = reader()
    except Exception as exc:  # noqa: BLE001 — SDK failures become events
        records.append(
            event(
                "camera",
                "sdk_open_failure",
                severity="warning",
                detail={"error": str(exc)},
            )
        )
        return records

    if temp is None:
        records.append(
            event(
                "camera",
                "sensor_unavailable",
                severity="info",
                detail={"metric": "sensor_temp_c", "reason": "sdk_returned_none"},
            )
        )
    else:
        records.append(sample("camera", "sensor_temp_c", float(temp), "C"))

    return records
