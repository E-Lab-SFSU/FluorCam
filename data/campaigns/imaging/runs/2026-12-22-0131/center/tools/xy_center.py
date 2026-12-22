"""Centre the Siemens star in the frame with small relative XY moves. Runs on the gateway.

Never homes (X/Y home sensorlessly into the frame, Z has no stop). Declares the
current spot as X150 Y150, moves X/Y only within +/-LIMIT_MM, verifies Klipper's
position after each move, and releases the motors at the end.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from star_center import star_center  # noqa: E402

from fluorcam_camera.exposure import offset_for_gain
from fluorcam_camera.grab import grab_frame
from fluorcam_camera.stage import MoonrakerHttp

REF = 150.0
LIMIT_MM = 15.0
CAL_MM = 2.0
FEED = 600                       # mm/min = 10 mm/s
EXP_US, GAIN = 15_000_000, 500
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
mr = MoonrakerHttp()
pos = [0.0, 0.0]                 # offset from start, mm
log = []


def move(dx, dy):
    if abs(dx) > LIMIT_MM or abs(dy) > LIMIT_MM:
        raise RuntimeError(f"refusing move to ({dx:+.2f}, {dy:+.2f}) mm: envelope +/-{LIMIT_MM}")
    tx, ty = REF + dx, REF + dy
    mr.gcode(f"G90\nG1 X{tx:.3f} Y{ty:.3f} F{FEED}\nM400")
    p = mr.query("toolhead=position")["toolhead"]["position"]
    if abs(p[0] - tx) > 0.01 or abs(p[1] - ty) > 0.01:
        raise RuntimeError(f"position mismatch: {p[:2]} vs {(tx, ty)}")
    pos[:] = [dx, dy]
    time.sleep(1.0)


def shoot(tag):
    f = grab_frame(exposure_us=EXP_US, gain=GAIN, offset=offset_for_gain(GAIN)).frame
    cx, cy, _ = star_center(f)
    h, w = f.shape
    off = (cx - (w - 1) / 2, cy - (h - 1) / 2)
    log.append({"tag": tag, "dx_mm": pos[0], "dy_mm": pos[1], "cx": cx, "cy": cy,
                "off_x_px": off[0], "off_y_px": off[1], "mean": float(f.mean())})
    print(f"{tag:8s} at ({pos[0]:+6.2f}, {pos[1]:+6.2f}) mm  star=({cx:7.1f}, {cy:7.1f})  "
          f"offset=({off[0]:+7.1f}, {off[1]:+7.1f}) px  mean={f.mean():.1f}", flush=True)
    t = Image.fromarray(f); t.thumbnail((960, 960)); t.save(OUT / f"{len(log):02d}_{tag}.png")
    return np.array([cx, cy]), np.array(off), f


try:
    st = mr.query("extruder=target", "toolhead=homed_axes", "webhooks=state")
    if st["webhooks"]["state"] != "ready" or st["extruder"]["target"] != 0 or st["toolhead"]["homed_axes"]:
        raise RuntimeError(f"precheck failed: {st}")
    mr.gcode(f"SET_KINEMATIC_POSITION X={REF} Y={REF} Z={REF}")

    c0, _, _ = shoot("start")
    move(CAL_MM, 0); cx_, _, _ = shoot("cal_x")
    move(0, CAL_MM); cy_, _, _ = shoot("cal_y")
    J = np.column_stack([(cx_ - c0) / CAL_MM, (cy_ - c0) / CAL_MM])   # px per mm, columns = X, Y
    um_per_px = 1000.0 / np.sqrt(abs(np.linalg.det(J)))
    print("J (px/mm) =", np.round(J, 2).tolist(), f" scale ~{um_per_px:.2f} um/px", flush=True)
    if min(np.linalg.norm(J[:, 0]), np.linalg.norm(J[:, 1])) * CAL_MM < 20:
        raise RuntimeError("calibration moves barely shifted the image; not trusting it")

    off = np.array([log[-1]["off_x_px"], log[-1]["off_y_px"]])
    for i in range(2):
        d = np.linalg.solve(J, -off)               # mm to move so the star lands on frame centre
        move(pos[0] + d[0], pos[1] + d[1])
        _, off, frame = shoot(f"centre{i + 1}")
        if np.hypot(*off) < 10:
            break
    Image.fromarray(frame).save(OUT / "final_full.png")
    summary = {"move_from_start_mm": [round(pos[0], 3), round(pos[1], 3)], "final_offset_px": off.round(1).tolist(),
               "J_px_per_mm": J.round(3).tolist(), "scale_um_per_px": round(um_per_px, 3),
               "exposure_us": EXP_US, "gain": GAIN}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)
finally:
    (OUT / "log.json").write_text(json.dumps(log, indent=2) + "\n")
    try:
        mr.gcode("M84")
        print(f"motors released at ({pos[0]:+.2f}, {pos[1]:+.2f}) mm from the start", flush=True)
    except Exception as e:  # noqa: BLE001
        print("M84 failed:", e, flush=True)
