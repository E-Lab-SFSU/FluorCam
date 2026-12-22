"""Score the dimming series with the old and the corrected focus score; write results.csv.

Usage: python analyze.py DATA_DIR [OUT_CSV]
DATA_DIR holds the .npy crops from capture.py. Needs numpy only.

old:  2x2 binning, gradient energy / mean^2        (focus.py at e5119d4)
new:  4x4 binning, gradient energy / contrast^2    (focus.py from e946239; contrast = p98 - p2)
Both use a centred 1400x1400 crop. Blur rows apply a Gaussian (sigma in px) to the 5 s frame.
"""
import csv
import sys
from pathlib import Path

import numpy as np

EXPOSURES_MS = [5000, 3000, 1800, 1000, 600]


def binned(a, b, crop=1400):
    h, w = a.shape
    side = min(crop, h, w); side -= side % (2 * b)
    y0, x0 = (h - side) // 2, (w - side) // 2
    c = a[y0:y0 + side, x0:x0 + side]
    n = side // b
    return c.reshape(n, b, n, b).mean(axis=(1, 3))


def energy(c):
    gx = c[1:-1, 2:] - c[1:-1, :-2]; gy = c[2:, 1:-1] - c[:-2, 1:-1]
    return float(np.mean(gx * gx + gy * gy))


def old_score(a):
    c = binned(a, 2); return energy(c) / max(float(c.mean()), 1e-6) ** 2


def new_score(a):
    c = binned(a, 4); lo, hi = np.percentile(c, [2, 98]); return energy(c) / max(float(hi - lo), 1e-6) ** 2


def blur(a, s):
    if s == 0:
        return a
    k = np.exp(-0.5 * (np.arange(-4 * s, 4 * s + 1) / s) ** 2); k /= k.sum()
    a = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, a)
    return np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 0, a)


def main():
    d = Path(sys.argv[1]); out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("results.csv")
    rows = []
    for fmt in ("raw8", "raw16"):
        frames = {e: np.load(d / f"{fmt}_exp{e:05d}ms.npy").astype(np.float64) for e in EXPOSURES_MS}
        o0, n0 = old_score(frames[5000]), new_score(frames[5000])
        for e in EXPOSURES_MS:
            a = frames[e]; o, n = old_score(a), new_score(a)
            rows.append({"format": fmt, "test": "dim", "exposure_ms": e, "blur_px": 0, "mean": round(float(a.mean()), 2),
                         "old": f"{o:.6g}", "new": f"{n:.6g}", "old_rel": round(o / o0, 3), "new_rel": round(n / n0, 3)})
        for s in (1, 2, 3):
            a = blur(frames[5000], s); o, n = old_score(a), new_score(a)
            rows.append({"format": fmt, "test": "blur", "exposure_ms": 5000, "blur_px": s, "mean": round(float(a.mean()), 2),
                         "old": f"{o:.6g}", "new": f"{n:.6g}", "old_rel": round(o / o0, 3), "new_rel": round(n / n0, 3)})
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
