"""Find a Siemens star in the frame and centre it with small XY moves.

Hardware-free: ``run_centering`` drives a ``move(dx_mm, dy_mm)`` callback
(offsets from the starting point) and a ``measure() -> offset_px`` callback
(star centre minus frame centre), so it can be tested with a fake stage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np


def star_center(frame: np.ndarray, bin_factor: int = 4, iters: int = 6, refine: int = 3) -> Tuple[float, float]:
    """Centre (x, y) in full-resolution pixels: least-squares intersection of the spoke edges.

    Every spoke edge lies on a line through the centre, and its gradient is
    perpendicular to that line, so edge pixels p with unit gradient g satisfy
    g . (c - p) = 0. Cauchy reweighting on the miss angle discounts edges that
    do not fit (the centre circle, the card's print texture, noise).

    Small errors in edge direction only cancel when the star is seen evenly on
    all sides, so the solve is repeated on the largest window centred on the
    previous estimate (``refine`` times).
    """
    a = np.asarray(frame, dtype=np.float64)
    if a.ndim != 2:
        raise ValueError("expected a 2-D mono frame")
    cx, cy = _solve_center(a, bin_factor, iters)
    h, w = a.shape
    for _ in range(refine):
        half = int(min(cx, cy, w - 1 - cx, h - 1 - cy))
        if half < 16 * bin_factor:
            break                                  # star too close to the edge for a useful window
        x0, y0 = int(round(cx)) - half, int(round(cy)) - half
        sx, sy = _solve_center(a[y0:y0 + 2 * half + 1, x0:x0 + 2 * half + 1], bin_factor, iters)
        nx, ny = sx + x0, sy + y0
        done = abs(nx - cx) < 0.05 and abs(ny - cy) < 0.05
        cx, cy = nx, ny
        if done:
            break
    return float(cx), float(cy)


def _solve_center(a: np.ndarray, bin_factor: int, iters: int) -> Tuple[float, float]:
    h, w = a.shape
    h4, w4 = h - h % bin_factor, w - w % bin_factor
    b = a[:h4, :w4].reshape(h4 // bin_factor, bin_factor, w4 // bin_factor, bin_factor).mean(axis=(1, 3))
    gy, gx = np.gradient(b)
    mag2 = gx * gx + gy * gy
    yy, xx = np.nonzero(mag2 > np.percentile(mag2, 90))
    g = np.stack([gx[yy, xx], gy[yy, xx]], axis=1)
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    p = np.stack([xx, yy], axis=1).astype(np.float64)
    wts = np.ones(len(p))
    c = np.array([b.shape[1] / 2.0, b.shape[0] / 2.0])
    r_min = 0.04 * min(b.shape)        # spokes alias into noise near the centre: ignore that zone
    for _ in range(iters):
        A = np.einsum("ni,nj,n->ij", g, g, wts)
        rhs = np.einsum("ni,n->i", g, (g * p).sum(1) * wts)
        c = np.linalg.solve(A, rhs)
        dist = np.linalg.norm(p - c, axis=1)
        ang = np.abs(((c - p) * g).sum(1)) / np.maximum(dist, 1e-6)   # sine of the edge's miss angle
        wts = 1.0 / (1.0 + (ang / (2 * max(float(np.median(ang)), 1e-3))) ** 2)
        wts[dist < r_min] = 0.0
    return float((c[0] + 0.5) * bin_factor - 0.5), float((c[1] + 0.5) * bin_factor - 0.5)


def frame_offset(frame: np.ndarray) -> np.ndarray:
    """Star centre minus frame centre, in pixels (x, y)."""
    h, w = np.asarray(frame).shape
    cx, cy = star_center(frame)
    return np.array([cx - (w - 1) / 2.0, cy - (h - 1) / 2.0])


def calibrate(off0: np.ndarray, off_x: np.ndarray, off_y: np.ndarray, cal_mm: float) -> np.ndarray:
    """Image shift per mm of gantry move: columns are +X and +Y (px/mm)."""
    return np.column_stack([(off_x - off0) / cal_mm, (off_y - off0) / cal_mm])


def scale_um_per_px(J: np.ndarray) -> float:
    return 1000.0 / float(np.sqrt(abs(np.linalg.det(J))))


@dataclass(frozen=True)
class CenteringPlan:
    cal_mm: float = 2.0
    tolerance_px: float = 10.0
    max_iter: int = 3
    max_step_mm: float = 10.0          # refuse a single correction larger than this
    min_cal_shift_px: float = 20.0     # a calibration move must shift the image at least this much


@dataclass
class CenteringResult:
    position_mm: Tuple[float, float]   # final offset from the starting point
    offset_px: Tuple[float, float]
    J_px_per_mm: List[List[float]]
    scale_um_per_px: float
    converged: bool
    samples: List[Dict[str, float]] = field(default_factory=list)


def run_centering(
    plan: CenteringPlan,
    move: Callable[[float, float], None],
    measure: Callable[[str], np.ndarray],
    J: Optional[np.ndarray] = None,
    log: Callable[[str], None] = lambda _m: None,
) -> CenteringResult:
    samples: List[Dict[str, float]] = []
    pos = np.zeros(2)

    def go(target: np.ndarray) -> None:
        move(float(target[0]), float(target[1]))
        pos[:] = target

    def shoot(tag: str) -> np.ndarray:
        off = np.asarray(measure(tag), dtype=float)
        samples.append({"stage": tag, "dx_mm": float(pos[0]), "dy_mm": float(pos[1]),
                        "off_x_px": float(off[0]), "off_y_px": float(off[1])})
        log(f"{tag:8s} at ({pos[0]:+7.3f}, {pos[1]:+7.3f}) mm  star offset ({off[0]:+7.1f}, {off[1]:+7.1f}) px")
        return off

    off = shoot("start")
    if J is None:
        go(np.array([plan.cal_mm, 0.0]))
        off_x = shoot("cal_x")
        go(np.array([0.0, plan.cal_mm]))
        off_y = shoot("cal_y")
        J = calibrate(off, off_x, off_y, plan.cal_mm)
        shifts = np.linalg.norm(J, axis=0) * plan.cal_mm
        if shifts.min() < plan.min_cal_shift_px:
            raise RuntimeError(f"calibration moves shifted the image only {shifts.round(1)} px; not trusting it")
        log(f"calibration: {np.round(J, 2).tolist()} px/mm, {scale_um_per_px(J):.2f} um/px")
        off = off_y

    converged = bool(np.hypot(*off) <= plan.tolerance_px)
    for i in range(plan.max_iter):
        if converged:
            break
        d = np.linalg.solve(J, -off)
        if np.hypot(*d) > plan.max_step_mm:
            raise RuntimeError(f"correction {d.round(2)} mm exceeds {plan.max_step_mm} mm")
        go(pos + d)
        off = shoot(f"centre{i + 1}")
        converged = bool(np.hypot(*off) <= plan.tolerance_px)

    return CenteringResult(
        position_mm=(float(pos[0]), float(pos[1])),
        offset_px=(float(off[0]), float(off[1])),
        J_px_per_mm=np.asarray(J).round(4).tolist(),
        scale_um_per_px=scale_um_per_px(J),
        converged=converged,
        samples=samples,
    )
