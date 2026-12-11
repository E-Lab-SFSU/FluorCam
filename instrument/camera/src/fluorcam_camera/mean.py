"""Mean intensity helpers for mono (or multi-channel) frames."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Tuple

import numpy as np


@dataclass(frozen=True)
class FrameStats:
    shape: Tuple[int, ...]
    dtype: str
    mean: float
    std: float
    mean_rgb: Tuple[float, float, float]

    def as_dict(self) -> Mapping[str, Any]:
        return {
            "shape": list(self.shape),
            "dtype": self.dtype,
            "mean": self.mean,
            "std": self.std,
            "mean_r": self.mean_rgb[0],
            "mean_g": self.mean_rgb[1],
            "mean_b": self.mean_rgb[2],
        }


def frame_stats(frame: np.ndarray) -> FrameStats:
    arr = np.asarray(frame, dtype=np.float64)
    if arr.ndim == 2:
        m = float(arr.mean())
        s = float(arr.std())
        rgb = (m, m, m)
    elif arr.ndim == 3 and arr.shape[-1] >= 3:
        # average over HxW for each channel
        ch = [float(arr[..., i].mean()) for i in range(3)]
        m = float(arr.mean())
        s = float(arr.std())
        rgb = (ch[0], ch[1], ch[2])
    else:
        m = float(arr.mean())
        s = float(arr.std())
        rgb = (m, m, m)
    return FrameStats(shape=tuple(int(x) for x in arr.shape), dtype=str(frame.dtype), mean=m, std=s, mean_rgb=rgb)


def save_preview_png(frame: np.ndarray, path: str) -> None:
    """Write an 8-bit preview PNG (stretch min–max for visibility)."""
    from PIL import Image

    arr = np.asarray(frame)
    if arr.ndim == 3 and arr.shape[-1] >= 3:
        plane = arr[..., :3].astype(np.float64)
        lo, hi = plane.min(), plane.max()
        if hi <= lo:
            out8 = np.zeros(plane.shape, dtype=np.uint8)
        else:
            out8 = ((plane - lo) * (255.0 / (hi - lo))).astype(np.uint8)
        Image.fromarray(out8, mode="RGB").save(path)
        return

    gray = arr.astype(np.float64)
    if gray.ndim > 2:
        gray = gray.reshape(gray.shape[0], gray.shape[1])
    lo, hi = gray.min(), gray.max()
    if hi <= lo:
        out8 = np.zeros(gray.shape, dtype=np.uint8)
    else:
        out8 = ((gray - lo) * (255.0 / (hi - lo))).astype(np.uint8)
    Image.fromarray(out8, mode="L").save(path)
