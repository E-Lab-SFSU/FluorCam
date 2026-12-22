"""Minimal Z-only gantry client over Moonraker, for focus sweeps.

Safety rules (the gantry has no Z stop yet):
- never homes; if Z is not homed, the start position is declared with
  SET_KINEMATIC_POSITION and released with M84 afterwards;
- never commands X or Y;
- every target is checked against the operator's envelope before it is sent,
  and Klipper's reported Z is checked after every move;
- refuses to start unless the nozzle heater target is 0.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Optional

DEFAULT_MOONRAKER = "http://192.168.50.1:7125"
KLIPPER_Z_MIN = -5.0
KLIPPER_Z_MAX = 347.0


class StageError(RuntimeError):
    pass


class MoonrakerHttp:
    def __init__(self, base_url: str = DEFAULT_MOONRAKER, timeout_s: float = 120.0) -> None:
        self.base = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def gcode(self, script: str) -> None:
        url = self.base + "/printer/gcode/script?" + urllib.parse.urlencode({"script": script})
        req = urllib.request.Request(url, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            body = json.load(r)
        if body.get("result") != "ok":
            raise StageError(f"klipper rejected {script!r}: {body}")

    def query(self, *objects: str) -> Dict[str, Any]:
        url = self.base + "/printer/objects/query?" + "&".join(objects)
        with urllib.request.urlopen(url, timeout=10) as r:
            return json.load(r)["result"]["status"]


class ZStage:
    """Relative Z moves inside [-down_mm, +up_mm] of where the camera starts."""

    def __init__(
        self,
        transport: MoonrakerHttp,
        up_mm: float,
        down_mm: float,
        feed_mm_s: float = 5.0,
        settle_s: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.t = transport
        self.up_mm = float(up_mm)
        self.down_mm = float(down_mm)
        self.feed = float(feed_mm_s) * 60.0
        self.settle_s = settle_s
        self.sleep = sleep
        self.z_ref: Optional[float] = None
        self.declared = False
        self.dz = 0.0

    def start(self) -> None:
        st = self.t.query("extruder=target", "toolhead=homed_axes,position", "webhooks=state")
        if st["webhooks"]["state"] != "ready":
            raise StageError(f"gantry not ready: {st['webhooks']}")
        if st["extruder"]["target"] != 0:
            raise StageError("nozzle heater target is not 0; refusing to move")
        self.t.gcode("SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0")
        if "z" in st["toolhead"]["homed_axes"]:
            self.z_ref = float(st["toolhead"]["position"][2])
        else:
            # Pick a reference so Klipper's soft limits never clip the envelope.
            self.z_ref = max(150.0, KLIPPER_Z_MIN + self.down_mm + 1.0)
            if self.z_ref + self.up_mm > KLIPPER_Z_MAX:
                raise StageError("envelope too large for Klipper's Z range")
            self.t.gcode(f"SET_KINEMATIC_POSITION Z={self.z_ref:.3f}")
            self.declared = True
        self.dz = 0.0

    def move(self, dz: float) -> None:
        if self.z_ref is None:
            raise StageError("call start() first")
        if not (-self.down_mm - 1e-9 <= dz <= self.up_mm + 1e-9):
            raise StageError(f"refusing dz={dz:+.3f} mm: envelope is -{self.down_mm} .. +{self.up_mm}")
        target = self.z_ref + dz
        self.t.gcode(f"G90\nG1 Z{target:.3f} F{self.feed:.0f}\nM400")
        z = float(self.t.query("toolhead=position")["toolhead"]["position"][2])
        if abs(z - target) > 0.01:
            raise StageError(f"position mismatch: Klipper Z={z:.3f}, expected {target:.3f}")
        self.dz = dz
        self.sleep(self.settle_s)

    def release(self) -> None:
        """Drop the made-up homed state (only when we declared it)."""
        if self.declared:
            self.t.gcode("M84")
            self.declared = False
