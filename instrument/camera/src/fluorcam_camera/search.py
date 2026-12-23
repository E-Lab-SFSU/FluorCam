"""Find the card anywhere on the bed, in absolute gantry XY.

Hardware-free: ``run_search`` drives ``goto(x, y)`` (absolute mm, after homing)
and ``grab(tag) -> frame`` callbacks, so it can be tested with a fake stage.

1. Coarse pass: one frame at each point of a grid over the reachable bed. The
   steps are small enough that a card of ``card_mm`` always lands partly in some
   frame (step <= card + field - 2 * overlap).
2. Classify: frames are binned (specks on the textured bed average out), and a
   pixel counts as card when it is ``contrast`` times brighter above black than
   the typical bed. The bed level comes from the coarse frames, most of which
   see only bed.
3. Every binned pixel is placed on a 1 mm map of the bed through J (content at
   pixel offset u from the frame centre lies at stage offset -J^-1 u). Bright
   cells are grouped into connected regions; regions under ``min_area_mm2`` are
   dropped. There may be more than one card (or a white plate).
4. Refine pass: a local grid around each region that covers a whole card, then
   the regions again from the union of all frames, largest first.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np


@dataclass(frozen=True)
class SearchPlan:
    x_range: Tuple[float, float] = (0.0, 355.0)
    y_range: Tuple[float, float] = (0.0, 364.0)
    margin_mm: float = 3.0              # stay this far inside the gantry range
    step_x_mm: float = 80.0             # coarse grid steps (card 63 mm, field ~44 x 25 mm)
    step_y_mm: float = 60.0
    bin_factor: int = 8
    contrast: float = 3.0               # card: brighter above black than this many bed levels
    min_card_frac: float = 0.02         # a frame "sees the card" above this fraction of card pixels
    cell_mm: float = 1.0                # bed map resolution
    refine: bool = True
    refine_step_frac: float = 0.8       # refine grid step as a fraction of the field
    card_mm: float = 63.3               # used to size the refine grid
    min_area_mm2: float = 150.0         # smaller bright regions are specks or reflections

    def __post_init__(self) -> None:
        if self.step_x_mm <= 0 or self.step_y_mm <= 0 or self.bin_factor < 1 or self.cell_mm <= 0:
            raise ValueError("steps, bin factor and cell size must be positive")


@dataclass
class Region:
    center_xy: Tuple[float, float]
    bbox_xy: Tuple[float, float, float, float]          # x0, y0, x1, y1
    area_mm2: float

    @property
    def size_mm(self) -> Tuple[float, float]:
        return (self.bbox_xy[2] - self.bbox_xy[0], self.bbox_xy[3] - self.bbox_xy[1])


@dataclass
class SearchResult:
    found: bool
    regions: List[Region]                                 # largest first
    threshold: float
    bed_level: float
    black_level: float
    frames: List[Dict[str, float]] = field(default_factory=list)
    map_card: Optional[np.ndarray] = None       # bool (ny, nx), row 0 at y_range[0] - pad
    map_seen: Optional[np.ndarray] = None
    map_origin_xy: Tuple[float, float] = (0.0, 0.0)


def grid_axis(lo: float, hi: float, step: float) -> List[float]:
    """Evenly spaced points from lo to hi, no further apart than step."""
    if hi <= lo:
        return [float((lo + hi) / 2)]
    n = max(1, math.ceil((hi - lo) / step)) + 1
    return [float(v) for v in np.linspace(lo, hi, n)]


def serpentine(xs: Sequence[float], ys: Sequence[float]) -> List[Tuple[float, float]]:
    """Row by row in Y, alternating X direction, so travel between frames stays short."""
    pts = []
    for i, y in enumerate(ys):
        row = xs if i % 2 == 0 else list(reversed(xs))
        pts.extend((float(x), float(y)) for x in row)
    return pts


def bin_frame(frame: np.ndarray, b: int) -> np.ndarray:
    f = np.asarray(frame, dtype=np.float32)
    h, w = (f.shape[0] // b) * b, (f.shape[1] // b) * b
    return f[:h, :w].reshape(h // b, b, w // b, b).mean(axis=(1, 3))


def field_mm(J: np.ndarray, frame_hw: Tuple[int, int]) -> Tuple[float, float]:
    """Field of view along gantry X and Y in mm (axis-aligned extent of the frame)."""
    h, w = frame_hw
    Ji = np.linalg.inv(J)
    corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [-w / 2, h / 2], [w / 2, h / 2]])
    mm = corners @ Ji.T
    return float(np.ptp(mm[:, 0])), float(np.ptp(mm[:, 1]))


def pixel_offsets_mm(binned_hw: Tuple[int, int], b: int, frame_hw: Tuple[int, int], J: np.ndarray) -> np.ndarray:
    """Stage offset (mm, from the frame's own XY) of the content at each binned pixel, shape (h, w, 2)."""
    bh, bw = binned_hw
    H, W = frame_hw
    yy, xx = np.mgrid[0:bh, 0:bw].astype(float)
    u = np.stack([xx * b + (b - 1) / 2 - (W - 1) / 2, yy * b + (b - 1) / 2 - (H - 1) / 2], axis=-1)
    return -(u @ np.linalg.inv(J).T)


class BedMap:
    """Votes per 1 mm cell: how often it was seen, and how often it looked like card."""

    def __init__(self, x_range, y_range, pad_mm: float, cell_mm: float) -> None:
        self.x0, self.y0 = x_range[0] - pad_mm, y_range[0] - pad_mm
        self.cell = cell_mm
        nx = int(math.ceil((x_range[1] - x_range[0] + 2 * pad_mm) / cell_mm)) + 1
        ny = int(math.ceil((y_range[1] - y_range[0] + 2 * pad_mm) / cell_mm)) + 1
        self.seen = np.zeros((ny, nx), np.int32)
        self.card = np.zeros((ny, nx), np.int32)

    def add(self, xy_mm: np.ndarray, is_card: np.ndarray) -> None:
        ix = np.floor((xy_mm[..., 0] - self.x0) / self.cell).astype(int).ravel()
        iy = np.floor((xy_mm[..., 1] - self.y0) / self.cell).astype(int).ravel()
        c = is_card.ravel()
        ok = (ix >= 0) & (iy >= 0) & (ix < self.seen.shape[1]) & (iy < self.seen.shape[0])
        np.add.at(self.seen, (iy[ok], ix[ok]), 1)
        np.add.at(self.card, (iy[ok], ix[ok]), c[ok].astype(np.int32))

    def card_cells(self) -> np.ndarray:
        return (self.seen > 0) & (self.card * 2 > self.seen)

    def regions(self, min_area_mm2: float) -> List["Region"]:
        """Connected (8-neighbour) card regions, largest first."""
        out = []
        lab = label_regions(self.card_cells())
        for k in range(1, int(lab.max()) + 1):
            iy, ix = np.nonzero(lab == k)
            area = len(ix) * self.cell ** 2
            if area < min_area_mm2:
                continue
            cx = self.x0 + (ix.mean() + 0.5) * self.cell
            cy = self.y0 + (iy.mean() + 0.5) * self.cell
            bbox = (self.x0 + ix.min() * self.cell, self.y0 + iy.min() * self.cell,
                    self.x0 + (ix.max() + 1) * self.cell, self.y0 + (iy.max() + 1) * self.cell)
            out.append(Region((float(cx), float(cy)), tuple(float(v) for v in bbox), float(area)))
        return sorted(out, key=lambda r: -r.area_mm2)


def label_regions(mask: np.ndarray) -> np.ndarray:
    """8-connected component labels (0 = background), numpy only."""
    lab = np.zeros(mask.shape, np.int32)
    h, w = mask.shape
    n = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        stack = [(y0, x0)]
        while stack:
            y, x = stack.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        stack.append((yy, xx))
    return lab


def classify_levels(binned: Sequence[np.ndarray], contrast: float) -> Tuple[float, float, float]:
    """(black, bed, threshold) from the coarse frames. Most of them see only bed."""
    allv = np.concatenate([b.ravel() for b in binned])
    black = float(np.percentile(allv, 0.5))
    meds = np.array([np.median(b) for b in binned])
    bed = float(np.percentile(meds, 25))
    thr = black + contrast * max(bed - black, 1e-6)
    sat = float(allv.max())
    if thr >= sat:                       # bed too bright for the ratio: fall back to halfway to the top
        thr = (bed + sat) / 2
    return black, bed, float(thr)


def run_search(
    plan: SearchPlan,
    goto: Callable[[float, float], None],
    grab: Callable[[str], np.ndarray],
    J: np.ndarray,
    log: Callable[[str], None] = lambda _m: None,
) -> SearchResult:
    J = np.asarray(J, dtype=float)
    lo_x, hi_x = plan.x_range[0] + plan.margin_mm, plan.x_range[1] - plan.margin_mm
    lo_y, hi_y = plan.y_range[0] + plan.margin_mm, plan.y_range[1] - plan.margin_mm
    pts = serpentine(grid_axis(lo_x, hi_x, plan.step_x_mm), grid_axis(lo_y, hi_y, plan.step_y_mm))
    log(f"coarse pass: {len(pts)} frames, steps {plan.step_x_mm:g} x {plan.step_y_mm:g} mm")

    shots: List[Tuple[str, Tuple[float, float], np.ndarray]] = []
    frame_hw = None
    for i, (x, y) in enumerate(pts):
        goto(x, y)
        f = grab(f"coarse_{i:02d}")
        frame_hw = f.shape[:2]
        shots.append(("coarse", (x, y), bin_frame(f, plan.bin_factor)))
        log(f"coarse {i + 1:2d}/{len(pts)} at X={x:7.2f} Y={y:7.2f}  median {np.median(shots[-1][2]):8.1f}")

    black, bed, thr = classify_levels([s[2] for s in shots], plan.contrast)
    log(f"levels: black {black:.1f}, bed {bed:.1f}, card threshold {thr:.1f}")
    fx, fy = field_mm(J, frame_hw)
    pad = max(fx, fy)
    bmap = BedMap(plan.x_range, plan.y_range, pad, plan.cell_mm)
    off_cache: Dict[Tuple[int, int], np.ndarray] = {}
    frames: List[Dict[str, float]] = []

    def add(kind: str, xy: Tuple[float, float], b: np.ndarray) -> float:
        key = b.shape
        if key not in off_cache:
            off_cache[key] = pixel_offsets_mm(b.shape, plan.bin_factor, frame_hw, J)
        is_card = b > thr
        bmap.add(off_cache[key] + np.array(xy), is_card)
        frac = float(is_card.mean())
        frames.append({"pass": kind, "x": round(xy[0], 3), "y": round(xy[1], 3), "card_frac": round(frac, 4)})
        return frac

    hits = [s for s in shots if add(*s) >= plan.min_card_frac]
    regions = bmap.regions(plan.min_area_mm2)
    if not hits or not regions:
        log("no frame showed a card")
        return SearchResult(False, [], thr, bed, black, frames, bmap.card_cells(), bmap.seen > 0,
                            (bmap.x0, bmap.y0))
    for r in regions:
        log(f"region at X={r.center_xy[0]:.2f} Y={r.center_xy[1]:.2f}, {r.area_mm2:.0f} mm^2 seen so far")

    if plan.refine:
        # Around each region, cover a whole card plus 10 mm of error on every side.
        sx, sy = plan.refine_step_frac * fx, plan.refine_step_frac * fy
        nx = max(1, math.ceil((plan.card_mm + 20.0 - fx) / sx) + 1)
        ny = max(1, math.ceil((plan.card_mm + 20.0 - fy) / sy) + 1)
        for j, r in enumerate(regions):
            c = r.center_xy
            xs = [min(max(c[0] + (k - (nx - 1) / 2) * sx, lo_x), hi_x) for k in range(nx)]
            ys = [min(max(c[1] + (k - (ny - 1) / 2) * sy, lo_y), hi_y) for k in range(ny)]
            rpts = serpentine(sorted(set(xs)), sorted(set(ys)))
            log(f"refine region {j + 1}: {len(rpts)} frames")
            for i, (x, y) in enumerate(rpts):
                goto(x, y)
                add("refine", (x, y), bin_frame(grab(f"refine{j + 1}_{i:02d}"), plan.bin_factor))
        regions = bmap.regions(plan.min_area_mm2)
        for i, r in enumerate(regions):
            log(f"card {i + 1}: centre X={r.center_xy[0]:.2f} Y={r.center_xy[1]:.2f}; "
                f"bounding box {r.size_mm[0]:.1f} x {r.size_mm[1]:.1f} mm, {r.area_mm2:.0f} mm^2")

    return SearchResult(True, regions, thr, bed, black, frames, bmap.card_cells(), bmap.seen > 0,
                        (bmap.x0, bmap.y0))
