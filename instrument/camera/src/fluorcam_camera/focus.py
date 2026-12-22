"""Focus metric and Z search for a sharp target (e.g. a Siemens star).

The search is hardware-free: it drives a ``move(dz_mm)`` callback and scores
frames from a ``measure() -> (sharpness, frame)`` callback, so it can be tested
with a fake stage. All offsets are relative to the starting Z (dz = 0).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np


def sharpness(frame: np.ndarray, crop: int = 1400, bin_factor: int = 2) -> Tuple[float, float]:
    """Return (gradient energy / mean^2, mean) over a centred square crop.

    Binning tames sensor noise at high gain; dividing by mean^2 makes the score
    insensitive to slow changes in illumination.
    """
    a = np.asarray(frame, dtype=np.float32)
    if a.ndim != 2:
        raise ValueError("expected a 2-D mono frame")
    h, w = a.shape
    side = min(crop, h, w)
    side -= side % (2 * bin_factor)
    y0, x0 = (h - side) // 2, (w - side) // 2
    c = a[y0:y0 + side, x0:x0 + side]
    n = side // bin_factor
    c = c.reshape(n, bin_factor, n, bin_factor).mean(axis=(1, 3))
    gx = c[1:-1, 2:] - c[1:-1, :-2]
    gy = c[2:, 1:-1] - c[:-2, 1:-1]
    mean = float(c.mean())
    return float(np.mean(gx * gx + gy * gy) / max(mean, 1e-6) ** 2), mean


@dataclass(frozen=True)
class SweepPlan:
    up_mm: float                       # max offset above the start
    down_mm: float                     # max offset below the start (positive number)
    coarse_mm: float = 10.0
    fine_mm: Sequence[float] = (2.0, 0.5)
    patience: int = 2                  # stop the coarse walk after this many non-improving steps
    backlash_mm: float = 1.0           # fine grids and the park are approached from below

    def __post_init__(self) -> None:
        if self.up_mm < 0 or self.down_mm < 0:
            raise ValueError("up_mm and down_mm are distances and must be >= 0")
        if self.coarse_mm <= 0 or any(s <= 0 for s in self.fine_mm):
            raise ValueError("step sizes must be > 0")

    def allowed(self, dz: float) -> bool:
        return -self.down_mm - 1e-9 <= dz <= self.up_mm + 1e-9


@dataclass
class SweepResult:
    best_dz_mm: float
    best_sharpness: float
    start_sharpness: float
    at_limit: bool                     # best sits on an envelope edge: the true peak may lie beyond
    samples: List[Dict[str, float]] = field(default_factory=list)


def run_sweep(
    plan: SweepPlan,
    move: Callable[[float], None],
    measure: Callable[[str], float],
    log: Callable[[str], None] = lambda _msg: None,
) -> SweepResult:
    """Coarse walk in the improving direction, then finer grids around the best.

    ``move(dz)`` must refuse anything outside the envelope itself as well; this
    function never asks for a target outside ``plan``.
    """
    samples: List[Dict[str, float]] = []
    pos = [0.0]

    def go(dz: float) -> None:
        if not plan.allowed(dz):
            raise RuntimeError(f"search asked for dz={dz:+.3f}, outside the envelope")
        move(dz)
        pos[0] = dz

    def score(dz: float, stage: str, cache: Dict[float, float]) -> float:
        key = round(dz, 3)
        if key not in cache:
            go(dz)
            s = measure(stage)
            cache[key] = s
            samples.append({"stage": stage, "dz_mm": key, "sharpness": s})
            log(f"{stage:9s} dz={key:+8.2f}  sharpness={s:.5f}")
        return cache[key]

    coarse: Dict[float, float] = {}
    start = score(0.0, "start", coarse)
    best = 0.0

    c = plan.coarse_mm
    candidates = [d for d in (c, -c) if plan.allowed(d)]
    if candidates:
        scored = {d: score(d, "coarse", coarse) for d in candidates}
        direction = max(scored, key=scored.get)
        if scored[direction] > start:
            best = direction
            step = direction
            misses = 0
            t = direction
            while plan.allowed(t + step) and misses < plan.patience:
                t += step
                if score(t, "coarse", coarse) > coarse[round(best, 3)]:
                    best, misses = t, 0
                else:
                    misses += 1

    window = c
    for s in plan.fine_mm:
        lo = max(best - window, -plan.down_mm)
        hi = min(best + window, plan.up_mm)
        pre = lo - plan.backlash_mm
        if plan.allowed(pre) and pre < pos[0]:
            go(pre)
        grid = np.round(np.arange(lo, hi + 1e-9, s), 3)
        fine: Dict[float, float] = {}
        for t in grid:
            score(float(t), f"fine{s:g}", fine)
        best = max(fine, key=fine.get)
        coarse.update(fine)
        window = s

    pre = best - plan.backlash_mm
    if plan.allowed(pre):
        go(pre)
    go(best)

    at_limit = abs(best - plan.up_mm) < 1e-6 or abs(best + plan.down_mm) < 1e-6
    return SweepResult(
        best_dz_mm=float(best),
        best_sharpness=float(coarse[round(best, 3)]),
        start_sharpness=float(start),
        at_limit=bool(at_limit),
        samples=samples,
    )


def fit_peak(samples: Sequence[Dict[str, float]], stage: Optional[str] = None) -> Optional[float]:
    """Vertex of a parabola through the top samples (optionally one stage only)."""
    pts = [(p["dz_mm"], p["sharpness"]) for p in samples if stage is None or p["stage"] == stage]
    if len(pts) < 3:
        return None
    pts.sort(key=lambda p: -p[1])
    top = np.array(pts[: min(7, len(pts))])
    if np.ptp(top[:, 0]) == 0:
        return None
    a, b, _ = np.polyfit(top[:, 0], top[:, 1], 2)
    if a >= 0:
        return None
    return float(-b / (2 * a))
