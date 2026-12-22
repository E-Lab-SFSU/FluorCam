"""Minimal gantry clients over Moonraker: Z for focus sweeps, XY for centring a target.

Safety rules (the gantry has no Z stop yet):
- never homes Z. X/Y may be homed, only with exactly ``G28 X Y``: a bare G28
  homes Z through the SV08 [homing_override];
- any G28 marks Z "homed" at 0 (``set_position_z: 0`` in [homing_override]),
  which is false, so Z homing is not trusted by default and every stage ends
  with M84;
- ZStage never commands X/Y and XYStage never commands Z;
- every target is checked against the operator's envelope before it is sent,
  and Klipper's reported position is checked after every move;
- refuses to start unless the nozzle heater target is 0.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, List, Optional, Tuple

DEFAULT_MOONRAKER = "http://192.168.50.1:7125"
KLIPPER_Z_MIN = -5.0
KLIPPER_Z_MAX = 347.0
HOME_XY = "G28 X Y"   # exactly this: a bare G28 homes Z through [homing_override]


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

    def gcode_store(self, count: int = 50) -> List[Dict[str, Any]]:
        with urllib.request.urlopen(self.base + f"/server/gcode_store?count={count}", timeout=10) as r:
            return json.load(r)["result"]["gcode_store"]


def precheck(t: MoonrakerHttp) -> Dict[str, Any]:
    st = t.query("extruder=target", "toolhead=homed_axes,position", "webhooks=state")
    if st["webhooks"]["state"] != "ready":
        raise StageError(f"gantry not ready: {st['webhooks']}")
    if st["extruder"]["target"] != 0:
        raise StageError("nozzle heater target is not 0; refusing to move")
    t.gcode("SET_HEATER_TEMPERATURE HEATER=extruder TARGET=0")
    return st


DEFAULT_ACCEL = 500.0   # mm/s^2: the SV08's stock 40000 slams the loosely mounted camera


class AccelLimit:
    """Lower the toolhead acceleration for a run and put the old value back.

    ``SET_VELOCITY_LIMIT`` lasts until Klipper restarts, so ``restore()`` must run
    (call it from a ``finally``). Homing moves also use this limit. ``accel`` of 0
    or less leaves the acceleration alone. A cap above the current limit is not
    applied: this only ever lowers it.
    """

    def __init__(self, transport: MoonrakerHttp, accel: float = DEFAULT_ACCEL) -> None:
        self.t = transport
        self.accel = float(accel)
        self.previous: Optional[float] = None

    def apply(self) -> Optional[float]:
        if self.accel <= 0:
            return None
        current = float(self.t.query("toolhead=max_accel")["toolhead"]["max_accel"])
        if self.accel >= current:
            return None
        self.t.gcode(f"SET_VELOCITY_LIMIT ACCEL={self.accel:.0f}")
        self.previous = current
        return current

    def restore(self) -> None:
        if self.previous is not None:
            self.t.gcode(f"SET_VELOCITY_LIMIT ACCEL={self.previous:.0f}")
            self.previous = None


def mcu_steps(t: MoonrakerHttp) -> Dict[str, int]:
    """Raw MCU step counters from GET_POSITION. They run on through homing.

    The reply is matched by order in Moonraker's console history, not by time:
    the gantry host's clock is not in step with the gateway's.
    """
    t.gcode("GET_POSITION")
    store = t.gcode_store()
    cmds = [i for i, g in enumerate(store) if g.get("type") == "command" and g["message"] == "GET_POSITION"]
    if not cmds:
        raise StageError("GET_POSITION not found in console history")
    for g in store[cmds[-1] + 1:]:
        m = re.search(r"mcu: ([^\n]*)", g["message"])
        if m:
            return {k: int(v) for k, v in (kv.split(":") for kv in m.group(1).split())}
    raise StageError("GET_POSITION reply not found")


def corexy_travel(before: Dict[str, int], after: Dict[str, int], step_mm: float) -> Tuple[float, float]:
    """XY distance moved between two MCU readings. CoreXY: A = x + y, B = x - y."""
    da = (after["stepper_x"] - before["stepper_x"]) * step_mm
    db = (after["stepper_y"] - before["stepper_y"]) * step_mm
    return (da + db) / 2.0, (da - db) / 2.0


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
        trust_z_homing: bool = False,
    ) -> None:
        self.t = transport
        self.trust_z_homing = trust_z_homing
        self.up_mm = float(up_mm)
        self.down_mm = float(down_mm)
        self.feed = float(feed_mm_s) * 60.0
        self.settle_s = settle_s
        self.sleep = sleep
        self.z_ref: Optional[float] = None
        self.declared = False
        self.dz = 0.0

    def start(self) -> None:
        st = precheck(self.t)
        # Without a Z stop, "z" in homed_axes only means some G28 ran (set_position_z: 0).
        if self.trust_z_homing and "z" in st["toolhead"]["homed_axes"]:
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


class XYStage:
    """XY moves within +/-envelope_mm of a centre point. Never commands Z.

    The centre is where the camera is now, or, after ``home=True``, either the
    point homing started from (recovered from the MCU step counters) or an
    absolute ``goto`` position. ``release()`` always sends M84.
    """

    def __init__(
        self,
        transport: MoonrakerHttp,
        envelope_mm: float,
        feed_mm_s: float = 10.0,
        travel_feed_mm_s: float = 50.0,
        settle_s: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
        x_range: Tuple[float, float] = (0.0, 355.0),
        y_range: Tuple[float, float] = (0.0, 364.0),
    ) -> None:
        self.t = transport
        self.envelope_mm = float(envelope_mm)
        self.feed = float(feed_mm_s) * 60.0
        self.travel_feed = float(travel_feed_mm_s) * 60.0
        self.settle_s = settle_s
        self.sleep = sleep
        self.x_range, self.y_range = x_range, y_range
        self.center: Optional[Tuple[float, float]] = None
        self.homed = False
        self.homing_travel_mm: Optional[Tuple[float, float]] = None
        self.offset = (0.0, 0.0)

    def _goto_abs(self, x: float, y: float, feed: float) -> None:
        self.t.gcode(f"G90\nG1 X{x:.3f} Y{y:.3f} F{feed:.0f}\nM400")
        pos = self.t.query("toolhead=position")["toolhead"]["position"]
        if abs(pos[0] - x) > 0.01 or abs(pos[1] - y) > 0.01:
            raise StageError(f"position mismatch: Klipper XY=({pos[0]:.3f}, {pos[1]:.3f}), expected ({x:.3f}, {y:.3f})")
        self.sleep(self.settle_s)

    def start(self, home: bool = False, goto: Optional[Tuple[float, float]] = None) -> None:
        if goto is not None and not home:
            raise StageError("goto needs home=True: XY positions only mean something after homing")
        st = precheck(self.t)
        if not home:
            self.t.gcode("SET_KINEMATIC_POSITION X=150 Y=150")
            self.center = (150.0, 150.0)
            self.offset = (0.0, 0.0)
            return
        sx = self.t.query("configfile=settings")["configfile"]["settings"]["stepper_x"]
        step_mm = sx["rotation_distance"] / (sx["full_steps_per_rotation"] * sx["microsteps"])
        before = mcu_steps(self.t)
        self.t.gcode(HOME_XY)
        after = mcu_steps(self.t)
        th = self.t.query("toolhead=position,homed_axes")["toolhead"]
        if "x" not in th["homed_axes"] or "y" not in th["homed_axes"]:
            raise StageError(f"X/Y not homed after {HOME_XY}: {th['homed_axes']!r}")
        self.homed = True
        self.homing_travel_mm = corexy_travel(before, after, step_mm)
        if goto is None:
            goto = (th["position"][0] - self.homing_travel_mm[0], th["position"][1] - self.homing_travel_mm[1])
        x, y = float(goto[0]), float(goto[1])
        if not (self.x_range[0] <= x <= self.x_range[1] and self.y_range[0] <= y <= self.y_range[1]):
            raise StageError(f"target ({x:.2f}, {y:.2f}) is outside the XY range")
        self._goto_abs(x, y, self.travel_feed)
        self.center = (x, y)
        self.offset = (0.0, 0.0)

    def move(self, dx: float, dy: float) -> None:
        if self.center is None:
            raise StageError("call start() first")
        if abs(dx) > self.envelope_mm + 1e-9 or abs(dy) > self.envelope_mm + 1e-9:
            raise StageError(f"refusing ({dx:+.3f}, {dy:+.3f}) mm: envelope is +/-{self.envelope_mm}")
        x, y = self.center[0] + dx, self.center[1] + dy
        if self.homed and not (self.x_range[0] <= x <= self.x_range[1] and self.y_range[0] <= y <= self.y_range[1]):
            raise StageError(f"refusing ({x:.2f}, {y:.2f}): outside the XY range")
        self._goto_abs(x, y, self.feed)
        self.offset = (dx, dy)

    def absolute(self) -> Optional[Tuple[float, float]]:
        """Absolute XY of the current point, or None when X/Y were not homed."""
        if not self.homed or self.center is None:
            return None
        return (self.center[0] + self.offset[0], self.center[1] + self.offset[1])

    def release(self) -> None:
        """Always M84: clears our SET_KINEMATIC_POSITION and the false Z homing any G28 leaves."""
        self.t.gcode("M84")
