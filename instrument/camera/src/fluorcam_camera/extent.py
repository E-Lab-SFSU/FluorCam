"""Find the card's edges in absolute gantry coordinates, and whether they are in reach.

Hardware-free: ``seek_edges`` drives ``move(dx, dy)`` (offsets in mm from the
start point, normally the homed star centre) and ``grab() -> frame``
callbacks, so it can be tested with a fake stage.

From the start it steps outward along each of +X, -X, +Y and -Y. At each stop it
looks for the card edge in the frame. It stops at the edge, or at the gantry
limit (``limits_mm``, offsets from the start), and says which. Image directions
come from J (image shift in px per mm of gantry move): content lying in stage
direction u is seen toward -J u in the frame.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

DIRECTIONS = {"+X": (1.0, 0.0), "-X": (-1.0, 0.0), "+Y": (0.0, 1.0), "-Y": (0.0, -1.0)}


def bright_threshold(frame: np.ndarray) -> float:
    """Card/background threshold from a frame on the card (fixed exposure afterwards)."""
    lo, hi = np.percentile(np.asarray(frame, dtype=np.float64), [5, 95])
    return float((lo + hi) / 2.0)


def edge_offset_px(
    frame: np.ndarray, J: np.ndarray, direction: Tuple[float, float], thr: float,
    card_frac: float = 0.3, bg_frac: float = 0.12, bin_factor: int = 4,
) -> Tuple[str, Optional[float]]:
    """Where the card ends, looking along stage ``direction``.

    Returns ("card", None) when the frame is card all the way, ("background", None)
    when there is no card in it, or ("edge", t) with t the edge's distance in px
    from the frame centre, measured along the image direction of ``direction``.
    Light card on a darker bed: the fraction of bright pixels per line along that
    direction drops from card level to background level at the edge.
    """
    a = np.asarray(frame, dtype=np.float64)
    h, w = a.shape
    h4, w4 = h - h % bin_factor, w - w % bin_factor
    b = a[:h4, :w4].reshape(h4 // bin_factor, bin_factor, w4 // bin_factor, bin_factor).mean(axis=(1, 3))
    g = -np.asarray(J, dtype=float) @ np.asarray(direction, dtype=float)
    g /= np.linalg.norm(g)
    bright = b > thr
    if abs(g[1]) >= abs(g[0]):                 # look along image rows
        frac = bright.mean(axis=1)
        sign = 1.0 if g[1] > 0 else -1.0
        centre = (b.shape[0] - 1) / 2.0
    else:                                      # along image columns
        frac = bright.mean(axis=0)
        sign = 1.0 if g[0] > 0 else -1.0
        centre = (b.shape[1] - 1) / 2.0
    if sign < 0:
        frac = frac[::-1]
    # frac now runs from the side behind us (toward the start) to the side ahead.
    if frac.min() >= card_frac:
        return "card", None
    if frac.max() < card_frac:
        return "background", None
    k = np.convolve(frac, np.ones(3) / 3.0, mode="same")
    last_card = int(np.nonzero(k >= card_frac)[0].max())
    after = np.nonzero(k[last_card:] < bg_frac)[0]
    if len(after) == 0:
        return "card", None                    # dims toward the frame edge but no clear background yet
    j = last_card + int(after[0])
    # Half way between the local card and background levels: a tilted edge drops
    # gradually across the frame, and its half-way line passes the frame centre.
    card_level = float(k[max(0, last_card - 12):last_card + 1].max())
    bg_level = float(k[j:j + 6].min())
    level = (card_level + bg_level) / 2.0
    i = int(np.nonzero(k[:j + 1] >= level)[0].max()) + 1
    i0 = max(i - 1, 0)
    t = i0 + (k[i0] - level) / max(k[i0] - k[i], 1e-9) if i > i0 else float(i)
    pos = t if sign > 0 else (len(frac) - 1 - t)
    return "edge", float(sign * (pos - centre) * bin_factor)


def edge_mm_from_start(
    cam_mm: Tuple[float, float], t_px: float, J: np.ndarray, direction: Tuple[float, float],
) -> float:
    """Distance of the edge from the start along ``direction``, in mm."""
    u = np.asarray(direction, dtype=float)
    g = -np.asarray(J, dtype=float) @ u
    px_per_mm = float(np.linalg.norm(g))
    return float(np.dot(cam_mm, u)) + t_px / px_per_mm


@dataclass
class EdgeResult:
    direction: str
    status: str                       # "edge", or "beyond_reach" when the limit came first
    distance_mm: Optional[float]      # from the start, along the direction
    last_offset_mm: float             # how far the camera went
    samples: List[Dict[str, object]] = field(default_factory=list)


def seek_edge(
    name: str,
    move: Callable[[float, float], None],
    grab: Callable[[str], np.ndarray],
    J: np.ndarray,
    thr: float,
    step_mm: float,
    limit_mm: float,
    backlash_mm: float = 0.5,
    log: Callable[[str], None] = lambda _m: None,
) -> EdgeResult:
    """Step from the start along one direction until the card edge shows up."""
    u = DIRECTIONS[name]
    samples: List[Dict[str, object]] = []
    s = 0.0
    while True:
        nxt = min(s + step_mm, limit_mm)
        if nxt <= s + 1e-6:
            return EdgeResult(name, "beyond_reach", None, s, samples)
        s = nxt
        dx, dy = u[0] * s, u[1] * s
        move(dx - backlash_mm, dy - backlash_mm)
        move(dx, dy)
        frame = grab(f"{name}_{s:05.1f}")
        status, t = edge_offset_px(frame, J, u, thr)
        samples.append({"offset_mm": round(s, 3), "status": status, "t_px": None if t is None else round(t, 2)})
        log(f"{name}: camera {s:6.2f} mm out, {status}" + (f" at {t:+.1f} px" if t is not None else ""))
        if status == "edge":
            return EdgeResult(name, "edge", edge_mm_from_start((dx, dy), t, J, u), s, samples)
        if status == "background":
            # Stepped past the edge between frames: the step is too big for the field.
            raise RuntimeError(f"{name}: no card in the frame at {s:.1f} mm; reduce the step")
        if s >= limit_mm - 1e-6:
            return EdgeResult(name, "beyond_reach", None, s, samples)


def field_along_mm(J: np.ndarray, frame_hw: Tuple[int, int], direction: Tuple[float, float]) -> float:
    """Field of view along a stage direction, in mm."""
    h, w = frame_hw
    g = -np.asarray(J, dtype=float) @ np.asarray(direction, dtype=float)
    px_per_mm = float(np.linalg.norm(g))
    span_px = w if abs(g[0]) >= abs(g[1]) else h
    return span_px / px_per_mm


def corners_from_edges(edges: Dict[str, EdgeResult]) -> Optional[Dict[str, Tuple[float, float]]]:
    """Corner offsets from the start (mm), when all four edges were found."""
    if any(edges[k].status != "edge" for k in DIRECTIONS):
        return None
    xp, xm = edges["+X"].distance_mm, -edges["-X"].distance_mm
    yp, ym = edges["+Y"].distance_mm, -edges["-Y"].distance_mm
    return {"+X+Y": (xp, yp), "-X+Y": (xm, yp), "-X-Y": (xm, ym), "+X-Y": (xp, ym)}


def in_reach(offset: Tuple[float, float], limits: Dict[str, float]) -> bool:
    return (-limits["-X"] <= offset[0] <= limits["+X"]) and (-limits["-Y"] <= offset[1] <= limits["+Y"])
