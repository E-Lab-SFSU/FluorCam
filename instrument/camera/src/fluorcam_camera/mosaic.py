"""Tile a card with XY moves, stitch the tiles, and measure the card's outline.

Capture (gateway, numpy only): ``plan_tiles`` lays a grid of stage offsets
over the requested area and ``run_capture`` drives ``move(dx, dy)`` and
``grab()`` callbacks, so it can be tested with a fake stage.

Stitch and measure (anywhere, needs OpenCV): ``stitch_tiles`` places every
tile from its stage offset through the calibration J (image shift in px per mm
of gantry move), refines the placements by phase correlation of the overlaps,
and refits J over the long baselines of the whole grid. ``measure_card`` fits
the four card edges in the composite and converts them to gantry mm through
the refitted J.

Conventions: a tile at stage offset d sees the scene shifted by J d, so its
origin sits at P = -J d in the mosaic (tile-0 pixels, before scaling).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np


# --------------------------------------------------------------------------- capture


def field_mm(J: np.ndarray, frame_hw: Tuple[int, int]) -> Tuple[float, float]:
    """Field of view along gantry X and Y, in mm (camera roughly aligned with the axes)."""
    J = np.asarray(J, dtype=float)
    h, w = frame_hw
    return float(w / np.linalg.norm(J[:, 0])), float(h / np.linalg.norm(J[:, 1]))


def camera_rotation_deg(J: np.ndarray) -> float:
    """Angle of the image x axis against gantry X, ignoring the X mirror."""
    J = np.asarray(J, dtype=float)
    return math.degrees(math.atan2(J[1, 0], abs(J[0, 0])))


def _axis_positions(extent: float, fov: float, overlap: float) -> List[float]:
    if extent <= fov:
        return [0.0]
    n = int(math.ceil((extent - fov) / (fov * (1.0 - overlap)))) + 1
    step = (extent - fov) / (n - 1)
    return [(i - (n - 1) / 2.0) * step for i in range(n)]


def plan_tiles(
    J: np.ndarray, frame_hw: Tuple[int, int], width_mm: float, height_mm: float, overlap: float = 0.25
) -> List[Dict[str, float]]:
    """Stage offsets (mm, from the start point) covering width x height, centred on the start.

    Rows run along gantry Y, columns along X, in raster order (every row from -X),
    so each tile is approached from the same side. Spacing is spread evenly, so the
    real overlap is at least ``overlap``.
    """
    if not 0.05 <= overlap <= 0.6:
        raise ValueError("overlap must be between 0.05 and 0.6")
    if abs(camera_rotation_deg(J)) > 10:
        raise ValueError("camera is rotated more than 10 deg from the gantry axes; the grid assumes alignment")
    fx, fy = field_mm(J, frame_hw)
    xs = _axis_positions(width_mm, fx, overlap)
    ys = _axis_positions(height_mm, fy, overlap)
    return [{"row": r, "col": c, "dx_mm": round(x, 4), "dy_mm": round(y, 4)}
            for r, y in enumerate(ys) for c, x in enumerate(xs)]


def run_capture(
    tiles: Sequence[Dict[str, float]],
    move: Callable[[float, float], None],
    grab: Callable[[Dict[str, float]], Dict[str, float]],
    backlash_mm: float = 0.5,
    log: Callable[[str], None] = lambda _m: None,
) -> List[Dict[str, float]]:
    """Visit every tile, approaching from (-backlash, -backlash), then return to the start.

    ``grab(tile)`` captures and saves the frame and returns extra fields for the log.
    """
    out = []
    try:
        for k, t in enumerate(tiles):
            dx, dy = t["dx_mm"], t["dy_mm"]
            if backlash_mm > 0:
                move(dx - backlash_mm, dy - backlash_mm)
            move(dx, dy)
            rec = dict(t)
            rec.update(grab(t))
            out.append(rec)
            log(f"tile {k + 1:2d}/{len(tiles)} r{t['row']} c{t['col']} at ({dx:+7.3f}, {dy:+7.3f}) mm"
                + (f"  mean {rec['mean']:.1f}" if "mean" in rec else ""))
    finally:
        if backlash_mm > 0:
            move(-backlash_mm, -backlash_mm)
        move(0.0, 0.0)
    return out


# --------------------------------------------------------------------------- stitch


def _cv2():
    try:
        import cv2
    except ImportError as exc:  # pragma: no cover - depends on the install
        raise RuntimeError("stitching needs OpenCV: pip install -e './instrument/camera[mosaic]'") from exc
    return cv2


def _highpass(a: np.ndarray, sigma: float) -> np.ndarray:
    cv2 = _cv2()
    a = a.astype(np.float32)
    return a - cv2.GaussianBlur(a, (0, 0), sigma)


def _overlap_crops(a: np.ndarray, b: np.ndarray, r: Tuple[int, int]):
    """Overlap of a and b when b's origin sits at r (px) in a's frame."""
    h, w = a.shape
    rx, ry = r
    x0, x1 = max(0, rx), min(w, rx + w)
    y0, y1 = max(0, ry), min(h, ry + h)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return None
    return a[y0:y1, x0:x1], b[y0 - ry:y1 - ry, x0 - rx:x1 - rx]


def pair_offset(a: np.ndarray, b: np.ndarray, r_pred: np.ndarray, min_side: int = 48) -> Optional[Tuple[np.ndarray, float]]:
    """Measured origin of b in a's frame, refined from ``r_pred`` by phase correlation.

    Returns (offset_px, response) or None when the predicted overlap is too small.
    """
    cv2 = _cv2()
    r = (int(round(r_pred[0])), int(round(r_pred[1])))
    crops = _overlap_crops(a, b, r)
    if crops is None or min(crops[0].shape) < min_side:
        return None
    ca, cb = (_highpass(c, 8.0) for c in crops)
    win = cv2.createHanningWindow((ca.shape[1], ca.shape[0]), cv2.CV_32F)
    (sx, sy), resp = cv2.phaseCorrelate(ca, cb, win)
    # b's content is a's shifted by s, so the true origin is r - s.
    return np.array([r[0] - sx, r[1] - sy]), float(resp)


@dataclass
class StitchResult:
    positions_px: np.ndarray          # (N, 2) tile origins in tile-0 px
    prior_px: np.ndarray              # (N, 2) origins predicted from the stage and J
    gains: np.ndarray                 # (N,) multiply each tile by this to match the others
    J_fit: Optional[np.ndarray]       # px per mm refitted over the whole grid
    fit_rms_px: Optional[float]       # tile scatter about the refitted J (stage repeatability)
    pairs: List[Dict[str, float]] = field(default_factory=list)


def _neighbours(tiles: Sequence[Dict[str, float]]) -> List[Tuple[int, int]]:
    idx = {(t["row"], t["col"]): i for i, t in enumerate(tiles)}
    out = []
    for (r, c), i in idx.items():
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            j = idx.get((r + dr, c + dc))
            if j is not None:
                out.append((i, j))
    return out


def fit_J(d_mm: np.ndarray, P_px: np.ndarray) -> Tuple[np.ndarray, float]:
    """Least-squares J from P = -J d + c. Returns (J, rms residual in px)."""
    A = np.column_stack([d_mm, np.ones(len(d_mm))])
    coef, *_ = np.linalg.lstsq(A, P_px, rcond=None)
    J = -coef[:2].T
    resid = P_px - A @ coef
    return J, float(np.sqrt(np.mean(np.sum(resid ** 2, axis=1))))


def stitch_tiles(
    tiles: Sequence[Dict[str, float]],
    frames: Sequence[np.ndarray],
    J: np.ndarray,
    min_response: float = 0.08,
    max_correction_px: float = 120.0,
    prior_weight: float = 1e-3,
    black: float = 0.0,
    passes: int = 2,
) -> StitchResult:
    """Place the tiles, re-predicting the overlaps from a J measured in the images.

    The calibration J only has to be close enough for the overlap crops to share
    content. On 21 December 2026 the 2 mm calibration was 5% short (backlash), and
    a single pass rejected 8 of 20 good overlaps for exceeding ``max_correction_px``.
    So after each pass, J is refitted from every confident overlap (response alone,
    ignoring the correction cap) and the next pass predicts from it.
    """
    res = _stitch_pass(tiles, frames, J, min_response, max_correction_px, prior_weight, black)
    for _ in range(passes - 1):
        J_next = fit_J_from_pairs(tiles, res.pairs, min_response)
        if J_next is None:
            break
        res = _stitch_pass(tiles, frames, J_next, min_response, max_correction_px, prior_weight, black)
    return res


def fit_J_from_pairs(
    tiles: Sequence[Dict[str, float]], pairs: Sequence[Dict[str, float]], min_response: float,
) -> Optional[np.ndarray]:
    """J from overlap offsets alone: each pair measures r = -J (d_j - d_i).

    Uses every pair above ``min_response`` whatever its correction, and drops
    pairs far from the fit (more than 3x the median residual, at least 3 px).
    Returns None when the steps don't span both axes.
    """
    good = [p for p in pairs if p["response"] >= min_response]
    if len(good) < 2:
        return None
    d = np.array([[t["dx_mm"], t["dy_mm"]] for t in tiles], dtype=float)
    D = np.array([d[p["j"]] - d[p["i"]] for p in good])
    R = np.array([[p["dx_px"], p["dy_px"]] for p in good])
    keep = np.ones(len(good), bool)
    J = None
    for _ in range(3):
        if keep.sum() < 2 or np.linalg.matrix_rank(D[keep]) < 2:
            return J
        coef, *_ = np.linalg.lstsq(D[keep], -R[keep], rcond=None)
        J = coef.T
        resid = np.linalg.norm(R + D @ J.T, axis=1)
        keep = resid <= max(3.0, 3.0 * float(np.median(resid[keep])))
    return J


def _stitch_pass(
    tiles: Sequence[Dict[str, float]],
    frames: Sequence[np.ndarray],
    J: np.ndarray,
    min_response: float,
    max_correction_px: float,
    prior_weight: float,
    black: float,
) -> StitchResult:
    """One placement: stage prior refined by the overlaps, then per-tile gains."""
    J = np.asarray(J, dtype=float)
    n = len(tiles)
    d = np.array([[t["dx_mm"], t["dy_mm"]] for t in tiles], dtype=float)
    prior = -(J @ d.T).T
    pairs = []
    for i, j in _neighbours(tiles):
        r_pred = prior[j] - prior[i]
        got = pair_offset(frames[i], frames[j], r_pred)
        if got is None:
            continue
        r, resp = got
        corr = r - r_pred
        ok = resp >= min_response and float(np.hypot(*corr)) <= max_correction_px
        pairs.append({"i": i, "j": j, "dx_px": float(r[0]), "dy_px": float(r[1]),
                      "correction_px": [round(float(corr[0]), 2), round(float(corr[1]), 2)],
                      "response": round(resp, 4), "used": bool(ok)})

    # Least squares: P_j - P_i = measured offset for each good pair, plus a weak pull
    # of every tile toward its stage prior (fixes the gauge and isolated tiles).
    used = [p for p in pairs if p["used"]]
    rows = len(used) + n
    A = np.zeros((rows, n))
    bx = np.zeros((rows, 2))
    for k, p in enumerate(used):
        A[k, p["i"]], A[k, p["j"]] = -1.0, 1.0
        bx[k] = (p["dx_px"], p["dy_px"])
    for k in range(n):
        A[len(used) + k, k] = prior_weight
        bx[len(used) + k] = prior_weight * prior[k]
    P, *_ = np.linalg.lstsq(A, bx, rcond=None)

    # Gains: log k_j - log k_i = log(mean_i / mean_j) over each good overlap.
    G = np.zeros((len(used) + 1, n))
    g = np.zeros(len(used) + 1)
    for k, p in enumerate(used):
        crops = _overlap_crops(frames[p["i"]], frames[p["j"]],
                               tuple(int(round(v)) for v in (P[p["j"]] - P[p["i"]])))
        if crops is None:
            continue
        mi, mj = (float(np.mean(c, dtype=np.float64)) - black for c in crops)
        if mi > 0 and mj > 0:
            G[k, p["i"]], G[k, p["j"]] = -1.0, 1.0
            g[k] = math.log(mi / mj)
    G[-1, :] = 1.0                               # mean log gain 0
    logk, *_ = np.linalg.lstsq(G, g, rcond=None)

    connected = sorted({p["i"] for p in used} | {p["j"] for p in used})
    J_fit, rms = (None, None)
    if len(connected) >= 3:
        dc = d[connected]
        if np.linalg.matrix_rank(np.column_stack([dc, np.ones(len(dc))])) == 3:
            J_fit, rms = fit_J(dc, P[connected])
    return StitchResult(positions_px=P, prior_px=prior, gains=np.exp(logk), J_fit=J_fit,
                        fit_rms_px=rms, pairs=pairs)


def _feather(h: int, w: int) -> np.ndarray:
    wx = np.minimum(np.arange(w) + 0.5, w - np.arange(w) - 0.5) / (w / 2.0)
    wy = np.minimum(np.arange(h) + 0.5, h - np.arange(h) - 0.5) / (h / 2.0)
    return (np.outer(wy, wx) ** 2).astype(np.float32) + 1e-6


def composite(
    frames: Sequence[np.ndarray], positions_px: np.ndarray, gains: Sequence[float],
    scale: float = 0.5, black: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Feather-blend the tiles. Returns (image float32, valid mask, origin in tile-0 px).

    A composite pixel c maps to tile-0 px as origin + c / scale.
    """
    cv2 = _cv2()
    P = np.asarray(positions_px, dtype=float)
    h, w = frames[0].shape
    sh, sw = max(1, int(round(h * scale))), max(1, int(round(w * scale)))
    origin = P.min(axis=0)
    off = np.round((P - origin) * scale).astype(int)
    H = int(off[:, 1].max()) + sh
    W = int(off[:, 0].max()) + sw
    num = np.zeros((H, W), np.float32)
    den = np.zeros((H, W), np.float32)
    feather = _feather(sh, sw)
    for f, (ox, oy), k in zip(frames, off, gains):
        t = (f.astype(np.float32) - black) * float(k)
        if scale != 1.0:
            t = cv2.resize(t, (sw, sh), interpolation=cv2.INTER_AREA)
        num[oy:oy + sh, ox:ox + sw] += t * feather
        den[oy:oy + sh, ox:ox + sw] += feather
    valid = den > 0
    img = np.zeros_like(num)
    img[valid] = num[valid] / den[valid]
    return img, valid, origin


def to_u8(img: np.ndarray, valid: Optional[np.ndarray] = None, lo: float = 0.5, hi: float = 99.5) -> np.ndarray:
    v = img[valid] if valid is not None and valid.any() else img
    a, b = np.percentile(v, [lo, hi])
    out = np.clip((img - a) / max(b - a, 1e-6) * 255.0, 0, 255).astype(np.uint8)
    if valid is not None:
        out[~valid] = 0
    return out


# --------------------------------------------------------------------------- card outline


@dataclass
class CardMeasurement:
    corners_px: List[List[float]]          # composite px, in order around the card
    sides_mm: List[float]                  # gantry mm through J, side k joins corner k and k+1
    corner_angles_deg: List[float]         # in gantry mm space
    long_mm: float
    short_mm: float
    diagonals_mm: List[float]
    sides_complete: List[bool]             # False when the side runs off the mosaic
    side_rms_px: List[float]
    side_samples: List[int]
    polarity: str

    @property
    def complete(self) -> bool:
        return all(self.sides_complete)


def _card_mask(small8: np.ndarray, valid: np.ndarray, polarity: str):
    cv2 = _cv2()
    vals = small8[valid].reshape(-1, 1)
    thr, _ = cv2.threshold(vals, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    k = max(3, int(0.06 * min(small8.shape)) | 1)
    kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    edge_zone = cv2.erode(valid.astype(np.uint8), np.ones((5, 5), np.uint8)) == 0
    edge_zone[[0, -1], :] = True
    edge_zone[:, [0, -1]] = True
    found = {}
    for pol in ("light", "dark"):
        m = ((small8 > thr) if pol == "light" else (small8 <= thr)) & valid
        # Drop specks first (the bed glitters): the large close would bridge them into one region.
        m = cv2.morphologyEx(m.astype(np.uint8) * 255, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kern)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cs:
            continue
        c = max(cs, key=cv2.contourArea)
        pts = c[:, 0, :]
        touch = float(np.mean(edge_zone[pts[:, 1], pts[:, 0]]))
        found[pol] = (c, touch, cv2.contourArea(c))
    # A light card that runs off the mosaic and a dark card on a light bed look the same
    # (the light region touches the edge), so "auto" means light and refuses that case.
    pol = "light" if polarity == "auto" else polarity
    if pol not in found:
        raise RuntimeError(f"no {pol} card region found")
    c, touch, _area = found[pol]
    if touch >= 0.5:
        raise RuntimeError(f"the {pol} region runs off the mosaic: widen the mosaic"
                           + (", or pass --card dark if the card is darker than the bed" if polarity == "auto" else ""))
    return pol, c, thr


def _line_intersect(l1, l2) -> np.ndarray:
    (vx1, vy1, x1, y1), (vx2, vy2, x2, y2) = l1, l2
    A = np.array([[vx1, -vx2], [vy1, -vy2]])
    t = np.linalg.solve(A, np.array([x2 - x1, y2 - y1]))
    return np.array([x1 + t[0] * vx1, y1 + t[0] * vy1])


def measure_card(
    img: np.ndarray, valid: np.ndarray, J: np.ndarray, scale: float,
    polarity: str = "auto", seg_max_side: int = 1600, samples_per_side: int = 160,
) -> CardMeasurement:
    """Fit the card's four edges in the composite and report them in gantry mm."""
    cv2 = _cv2()
    img = np.asarray(img, dtype=np.float32)
    f = min(1.0, seg_max_side / max(img.shape))
    small = cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 1 else img
    vsmall = (cv2.resize(valid.astype(np.uint8), (small.shape[1], small.shape[0]),
                         interpolation=cv2.INTER_NEAREST) > 0) if f < 1 else valid
    pol, contour, _ = _card_mask(to_u8(small, vsmall), vsmall, polarity)
    box = cv2.boxPoints(cv2.minAreaRect(contour)) / f            # composite px
    centre = box.mean(axis=0)
    # order corners counter-clockwise in image coordinates, starting top-left-ish
    ang = np.arctan2(box[:, 1] - centre[1], box[:, 0] - centre[0])
    box = box[np.argsort(ang)]

    vals = img[valid]
    inside = cv2.pointPolygonTest(box.astype(np.float32).reshape(-1, 1, 2), (float(centre[0]), float(centre[1])), False)
    if inside < 0:
        raise RuntimeError("card box is degenerate")
    # Card / background levels from the coarse mask, for the edge threshold.
    mask_full = np.zeros(img.shape, np.uint8)
    cv2.fillPoly(mask_full, [np.round(box).astype(np.int32)], 1)
    in_v = img[(mask_full > 0) & valid]
    out_v = img[(mask_full == 0) & valid]
    if len(in_v) == 0 or len(out_v) == 0:
        raise RuntimeError("card fills the whole mosaic or none of it; widen the mosaic")
    contrast = abs(float(np.median(in_v)) - float(np.median(out_v)))
    contrast = max(contrast, 1e-3 * float(np.ptp(vals)))
    sign = -1.0 if pol == "light" else 1.0         # stepping outward: light card -> darker background

    side_len = [np.linalg.norm(box[(k + 1) % 4] - box[k]) for k in range(4)]
    R = int(max(12, 0.03 * min(side_len)))
    offs = np.arange(-R, R + 1, dtype=np.float32)
    validf = valid.astype(np.float32)
    lines, rms, nsamp, complete = [], [], [], []
    for k in range(4):
        p0, p1 = box[k], box[(k + 1) % 4]
        t = (p1 - p0) / np.linalg.norm(p1 - p0)
        nrm = np.array([t[1], -t[0]])
        if np.dot(nrm, (p0 + p1) / 2 - centre) < 0:
            nrm = -nrm
        s = np.linspace(0.12, 0.88, samples_per_side, dtype=np.float32)
        q = p0[None, :] + s[:, None] * (p1 - p0)[None, :]
        mx = (q[:, 0:1] + offs[None, :] * nrm[0]).astype(np.float32)
        my = (q[:, 1:2] + offs[None, :] * nrm[1]).astype(np.float32)
        prof = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        vprof = cv2.remap(validf, mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        dprof = sign * np.diff(prof, axis=1)
        pts = []
        for i in range(len(s)):
            if vprof[i].min() < 1:
                continue
            j = int(np.argmax(dprof[i]))
            if dprof[i, j] < 0.15 * contrast or j == 0 or j == len(dprof[i]) - 1:
                continue
            a_, b_, c_ = dprof[i, j - 1], dprof[i, j], dprof[i, j + 1]
            den = a_ - 2 * b_ + c_
            delta = 0.5 * (a_ - c_) / den if den != 0 else 0.0
            o = offs[j] + 0.5 + float(np.clip(delta, -0.5, 0.5))
            pts.append(q[i] + o * nrm)
        good = len(pts) >= max(8, int(0.3 * len(s)))
        complete.append(bool(good and len(pts) >= 0.6 * len(s)))
        if not good:
            raise RuntimeError(f"card side {k} has too few edge samples ({len(pts)}); does it run off the mosaic?")
        pts = np.array(pts, dtype=np.float32)
        vx, vy, x0, y0 = cv2.fitLine(pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        res = (pts[:, 0] - x0) * vy - (pts[:, 1] - y0) * vx
        lines.append((float(vx), float(vy), float(x0), float(y0)))
        rms.append(round(float(np.sqrt(np.mean(res ** 2))), 3))
        nsamp.append(len(pts))

    corners = [_line_intersect(lines[(k - 1) % 4], lines[k]) for k in range(4)]
    Jinv = np.linalg.inv(np.asarray(J, dtype=float))
    to_mm = lambda v: Jinv @ (np.asarray(v) / scale)          # noqa: E731  composite px -> gantry mm
    sides_v = [to_mm(corners[(k + 1) % 4] - corners[k]) for k in range(4)]
    sides = [float(np.linalg.norm(v)) for v in sides_v]
    angles = []
    for k in range(4):
        a_, b_ = -sides_v[(k - 1) % 4], sides_v[k]
        cosang = float(np.dot(a_, b_) / (np.linalg.norm(a_) * np.linalg.norm(b_)))
        angles.append(round(math.degrees(math.acos(max(-1.0, min(1.0, cosang)))), 3))
    pair_a, pair_b = (sides[0] + sides[2]) / 2, (sides[1] + sides[3]) / 2
    diag = [float(np.linalg.norm(to_mm(corners[2] - corners[0]))), float(np.linalg.norm(to_mm(corners[3] - corners[1])))]
    return CardMeasurement(
        corners_px=[[round(float(c[0]), 2), round(float(c[1]), 2)] for c in corners],
        sides_mm=[round(v, 4) for v in sides], corner_angles_deg=angles,
        long_mm=round(max(pair_a, pair_b), 4), short_mm=round(min(pair_a, pair_b), 4),
        diagonals_mm=[round(v, 4) for v in diag], sides_complete=complete,
        side_rms_px=rms, side_samples=nsamp, polarity=pol,
    )


def compare_dimensions(m: CardMeasurement, expect_mm: Sequence[float]) -> Dict[str, object]:
    """Measured long/short sides against the expected card size (order-free)."""
    e_long, e_short = max(expect_mm), min(expect_mm)
    out = {"expected_mm": [e_long, e_short], "measured_mm": [m.long_mm, m.short_mm]}
    for name, meas, exp in (("long", m.long_mm, e_long), ("short", m.short_mm, e_short)):
        out[f"{name}_error_mm"] = round(meas - exp, 4)
        out[f"{name}_error_pct"] = round(100.0 * (meas - exp) / exp, 4)
    out["complete"] = m.complete
    return out


# --------------------------------------------------------------------------- QR code


def decode_qr(img: np.ndarray) -> List[str]:
    """Decode every QR code in an image (any size, mono or colour). Tries a few rescalings."""
    cv2 = _cv2()
    a = np.asarray(img)
    if a.ndim == 3:
        a = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    a = to_u8(a.astype(np.float32), None, 0.5, 99.5)
    det = cv2.QRCodeDetector()
    texts: List[str] = []
    long_side = max(a.shape)
    for target in (None, 1600, 1000, 2400):
        b = a if target is None or target == long_side else cv2.resize(
            a, None, fx=target / long_side, fy=target / long_side,
            interpolation=cv2.INTER_AREA if target < long_side else cv2.INTER_CUBIC)
        for c in (b, 255 - b):
            ok, decoded, _pts, _ = det.detectAndDecodeMulti(c)
            if ok:
                texts += [t for t in decoded if t and t not in texts]
        if texts:
            break
    return texts


_NUM = r"(\d+(?:\.\d+)?)"
_UNIT = r"\s*(mm|cm|in|inch|inches|\")?"


def parse_dimensions(text: str) -> Dict[str, object]:
    """Pick dimension-like groups out of free text, e.g. '85.6 x 54 mm' or 'W=100mm'.

    Returns {'groups': [[a, b, ...] in mm], 'values': [[name, mm], ...]}. Units
    default to mm; cm and inches are converted.
    """
    factor = {"cm": 10.0, "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4}
    groups = []
    sep = _UNIT + r"\s*(?:x|×|X|\*)\s*"
    for m in re.finditer(_NUM + sep + _NUM + r"(?:" + sep + _NUM + r")?" + _UNIT, text):
        g = m.groups()                       # n1 u1 n2 [u2 n3] u_last
        nums = [float(v) for v in (g[0], g[2], g[4]) if v is not None]
        unit = next((u for u in (g[5], g[3], g[1]) if u), "mm")
        k = factor.get(unit.lower(), 1.0)
        groups.append([round(v * k, 4) for v in nums])
    values = []
    for m in re.finditer(r"([A-Za-z_][A-Za-z_ ]{0,20}?)\s*[:=]\s*" + _NUM + _UNIT, text):
        k = factor.get((m.group(3) or "mm").lower(), 1.0)
        values.append([m.group(1).strip(), round(float(m.group(2)) * k, 4)])
    return {"groups": groups, "values": values}
