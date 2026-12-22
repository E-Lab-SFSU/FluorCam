"""Home X/Y only (never Z), return to the Siemens star, re-centre, record its absolute XY.

- Sends exactly "G28 X Y". A bare G28 would home Z through [homing_override].
- Uses the MCU step counters (continuous through homing) to measure how far
  homing moved the toolhead, then returns there.
- [homing_override] set_position_z: 0 marks Z "homed" at 0 during any G28; that
  is false, so all motors are released (M84) at the end to clear it.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from star_center import star_center  # noqa: E402

from fluorcam_camera.exposure import offset_for_gain
from fluorcam_camera.grab import grab_frame
from fluorcam_camera.stage import DEFAULT_MOONRAKER, MoonrakerHttp

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
J = np.array(json.loads(Path(sys.argv[2]).read_text())["J_px_per_mm"])   # px/mm from the last centring
EXP_US, GAIN = 15_000_000, 500
RETURN_FEED = 3000               # 50 mm/s
NUDGE_FEED = 600
MAX_NUDGE_MM = 10.0
mr = MoonrakerHttp()
log = {"steps": []}


def gcode_store():
    with urllib.request.urlopen(DEFAULT_MOONRAKER + "/server/gcode_store?count=50", timeout=10) as r:
        return json.load(r)["result"]["gcode_store"]


def mcu_steps():
    # Match by order, not time: the gantry host's clock is not in step with the gateway's.
    mr.gcode("GET_POSITION")
    store = gcode_store()
    last_cmd = max(i for i, g in enumerate(store) if g["type"] == "command" and g["message"] == "GET_POSITION")
    for g in store[last_cmd + 1:]:
        m = re.search(r"mcu: ([^\n]*)", g["message"])
        if m:
            return {k: int(v) for k, v in (kv.split(":") for kv in m.group(1).split())}
    raise RuntimeError("GET_POSITION output not found")


def toolhead():
    st = mr.query("toolhead=position,homed_axes")["toolhead"]
    return st["position"], st["homed_axes"]


def move_abs(x, y, feed):
    mr.gcode(f"G90\nG1 X{x:.3f} Y{y:.3f} F{feed}\nM400")
    p, _ = toolhead()
    if abs(p[0] - x) > 0.01 or abs(p[1] - y) > 0.01:
        raise RuntimeError(f"position mismatch {p[:2]} vs {(x, y)}")
    time.sleep(1.0)


def shoot(tag):
    f = grab_frame(exposure_us=EXP_US, gain=GAIN, offset=offset_for_gain(GAIN)).frame
    cx, cy, _ = star_center(f)
    h, w = f.shape
    off = np.array([cx - (w - 1) / 2, cy - (h - 1) / 2])
    p, _ = toolhead()
    log["steps"].append({"tag": tag, "x": p[0], "y": p[1], "cx": cx, "cy": cy, "off_px": off.round(2).tolist()})
    print(f"{tag:8s} X={p[0]:8.3f} Y={p[1]:8.3f}  star offset=({off[0]:+7.1f}, {off[1]:+7.1f}) px", flush=True)
    t = Image.fromarray(f); t.thumbnail((960, 960)); t.save(OUT / f"{len(log['steps']):02d}_{tag}.png")
    return off, f


try:
    st = mr.query("extruder=target", "toolhead=homed_axes", "webhooks=state", "configfile=settings")
    if st["webhooks"]["state"] != "ready" or st["extruder"]["target"] != 0 or st["toolhead"]["homed_axes"]:
        raise RuntimeError("precheck failed")
    sx = st["configfile"]["settings"]["stepper_x"]
    step_mm = sx["rotation_distance"] / (sx["full_steps_per_rotation"] * sx["microsteps"])

    before = mcu_steps()
    print("mcu before:", before, flush=True)
    HOME_CMD = "G28 X Y"         # never a bare G28 and never Z
    assert HOME_CMD == "G28 X Y"
    mr.gcode(HOME_CMD)
    after = mcu_steps()
    p, homed = toolhead()
    print("mcu after: ", after, " toolhead:", p[:3], " homed_axes:", homed, flush=True)
    if "x" not in homed or "y" not in homed:
        raise RuntimeError(f"X/Y not homed: {homed!r}")

    dA = (after["stepper_x"] - before["stepper_x"]) * step_mm
    dB = (after["stepper_y"] - before["stepper_y"]) * step_mm
    dx, dy = (dA + dB) / 2, (dA - dB) / 2          # CoreXY: A = x + y, B = x - y
    tx, ty = p[0] - dx, p[1] - dy
    log.update(step_mm=step_mm, mcu_before=before, mcu_after=after, homing_travel_mm=[dx, dy],
               return_target=[tx, ty], z_after_homing=p[2], homed_after=homed)
    print(f"homing travel dX={dx:+.3f} dY={dy:+.3f} mm -> start was X={tx:.3f} Y={ty:.3f}", flush=True)
    if not (0 <= tx <= 355 and 0 <= ty <= 364):
        raise RuntimeError("computed start is outside the X/Y range; not returning")

    move_abs(tx, ty, RETURN_FEED)
    off, f = shoot("return")
    for i in range(2):
        if np.hypot(*off) < 10:
            break
        d = np.linalg.solve(J, -off)
        if np.hypot(*d) > MAX_NUDGE_MM:
            raise RuntimeError(f"correction {d} mm too large")
        p, _ = toolhead()
        move_abs(p[0] + d[0], p[1] + d[1], NUDGE_FEED)
        off, f = shoot(f"centre{i + 1}")
    Image.fromarray(f).save(OUT / "final_full.png")
    p, _ = toolhead()
    log["target_center_xy"] = [round(p[0], 3), round(p[1], 3)]
    log["final_offset_px"] = off.round(2).tolist()
    print(json.dumps({"target_center_xy": log["target_center_xy"], "final_offset_px": log["final_offset_px"],
                      "return_error_px": log["steps"][0]["off_px"]}), flush=True)
finally:
    (OUT / "log.json").write_text(json.dumps(log, indent=2, default=float) + "\n")
    try:
        mr.gcode("M84")      # clears the false Z homing from set_position_z (and X/Y homing)
        print("motors released; homed_axes now:", repr(toolhead()[1]), flush=True)
    except Exception as e:  # noqa: BLE001
        print("M84 failed:", e, flush=True)
