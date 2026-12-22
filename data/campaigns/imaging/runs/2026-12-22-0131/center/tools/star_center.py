"""Locate a Siemens star's centre: least-squares intersection of its radial edges.

Every spoke edge lies on a line through the centre, and its gradient is
perpendicular to that line, so for edge pixels p with gradient g the centre c
satisfies g . (c - p) = 0. Solve the weighted 2x2 normal equations, then
reweight to drop edges that don't fit (the centre circle, card border, noise).
"""
import numpy as np


def star_center(frame, bin_factor=4, iters=4):
    a = np.asarray(frame, dtype=np.float64)
    h, w = a.shape
    h4, w4 = h - h % bin_factor, w - w % bin_factor
    b = a[:h4, :w4].reshape(h4 // bin_factor, bin_factor, w4 // bin_factor, bin_factor).mean(axis=(1, 3))
    gy, gx = np.gradient(b)
    mag2 = gx * gx + gy * gy
    thr = np.percentile(mag2, 90)                    # strongest 10% of edges
    yy, xx = np.nonzero(mag2 > thr)
    g = np.stack([gx[yy, xx], gy[yy, xx]], axis=1)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    p = np.stack([xx, yy], axis=1).astype(np.float64)
    wts = np.ones(len(p))
    for _ in range(iters):
        A = (g[:, :, None] * g[:, None, :] * wts[:, None, None]).sum(0)
        rhs = ((g * p).sum(1, keepdims=True) * g * wts[:, None]).sum(0)
        c = np.linalg.solve(A, rhs)
        r = np.abs(((c - p) * g).sum(1))             # distance of the edge line from c
        s = max(np.median(r), 0.5)
        wts = 1.0 / (1.0 + (r / (2 * s)) ** 2)       # Cauchy reweighting
    # centre in full-resolution pixel coordinates (x, y)
    cx = (c[0] + 0.5) * bin_factor - 0.5
    cy = (c[1] + 0.5) * bin_factor - 0.5
    return float(cx), float(cy), float(np.median(r) * bin_factor)


if __name__ == "__main__":
    import sys
    from PIL import Image
    for f in sys.argv[1:]:
        im = np.array(Image.open(f))
        cx, cy, res = star_center(im)
        h, w = im.shape
        print(f"{f}: centre=({cx:.1f}, {cy:.1f})  frame centre=({(w - 1) / 2:.1f}, {(h - 1) / 2:.1f})  "
              f"offset=({cx - (w - 1) / 2:+.1f}, {cy - (h - 1) / 2:+.1f}) px  median residual={res:.2f} px")
