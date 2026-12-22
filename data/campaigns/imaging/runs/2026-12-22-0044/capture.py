"""Dimming series at fixed focus: the script that captured this run (on the gateway).

Usage: python capture.py OUT_DIR   (after . ~/fluorcam-data/sdk/playerone/env.sh)
Saves a 1600x1600 centre crop per exposure, RAW8 then RAW16, as .npy.
"""
import sys, numpy as np
from pathlib import Path
from fluorcam_camera.grab import grab_frame
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for raw16 in (False, True):
    for exp in (5_000_000, 3_000_000, 1_800_000, 1_000_000, 600_000):
        f = grab_frame(exposure_us=exp, gain=389, offset=6, raw16=raw16).frame
        h, w = f.shape; c = f[h//2-800:h//2+800, w//2-800:w//2+800]
        name = f"{'raw16' if raw16 else 'raw8'}_exp{exp//1000:05d}ms.npy"
        np.save(out / name, c); print(name, c.dtype, float(c.mean()), flush=True)
