"""Raise the camera in fixed Z steps and grab one frame at each (run inline on the gateway, 2026-12-22).

Usage: python zsteps.py OUT_DIR   (camera package at 7e59789; SDK env sourced)
Moves Z only, up only (0, +30, +60, +90, +120 mm from where the camera is), at 5 mm/s
with acceleration capped at 500 mm/s^2, then restores acceleration and sends M84.
"""
import json
import sys
from pathlib import Path

from PIL import Image

from fluorcam_camera.focus import sharpness
from fluorcam_camera.grab import grab_frame
from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, ZStage

out = Path(sys.argv[1])
t = MoonrakerHttp(DEFAULT_MOONRAKER)
z = ZStage(t, up_mm=120, down_mm=0, feed_mm_s=5.0, settle_s=2.0)
acc = AccelLimit(t, 500.0)
rows = []
try:
    acc.apply()
    z.start()
    for dz in (0, 30, 60, 90, 120):
        if dz:
            z.move(float(dz))
        r = grab_frame(index=0, exposure_us=22312, gain=210, offset=6, raw16=False)
        s, m = sharpness(r.frame)
        Image.fromarray(r.frame).save(out / f"dz{dz:+04d}.png")
        p = Image.fromarray(r.frame)
        p.thumbnail((640, 640))
        p.save(out / f"dz{dz:+04d}_small.png")
        rows.append({"dz": dz, "sharpness": s, "mean": m})
        print(rows[-1], flush=True)
finally:
    acc.restore()
    z.release()
(out / "steps.json").write_text(json.dumps(rows, indent=2))
print("left at dz", z.dz)
