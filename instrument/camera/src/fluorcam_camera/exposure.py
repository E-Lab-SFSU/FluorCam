"""Software auto-exposure for the Uranus-M PRO (IMX585).

Model: signal above black is proportional to exposure_us * 10**(gain / 200)
(Player One gain is in 0.1 dB). The loop scales that product to bring a
brightness percentile to a target fraction of full scale, then splits it into
exposure and gain:

- hold gain at ``base_gain`` (210 = HCG / unity gain: low read noise, 1 e/ADU)
  and vary exposure;
- above ``max_exposure_us``, raise gain (up to ``max_gain``; 500 is the vendor's
  lowest-read-noise point, more gain adds no SNR);
- below ``min_exposure_us``, lower gain toward 0 (highest dynamic range).

The camera's built-in auto exposure is not used: it caps exposure at 1 s and
targets mean brightness.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Tuple

import numpy as np

# Vendor presets from POAGetGainsAndOffsets on our camera (11 December 2026 SDK).
GAIN_HCG = 210
GAIN_LOWEST_RN = 500
OFFSET_PRESETS: Tuple[Tuple[int, int], ...] = ((0, 3), (GAIN_HCG, 6), (GAIN_LOWEST_RN, 120))


def offset_for_gain(gain: int) -> int:
    """Vendor offset preset for the highest preset gain at or below `gain`."""
    off = OFFSET_PRESETS[0][1]
    for g, o in OFFSET_PRESETS:
        if gain >= g:
            off = o
    return off


@dataclass(frozen=True)
class ExposureSettings:
    exposure_us: int
    gain: int

    @property
    def effective_us(self) -> float:
        """Exposure scaled to gain 0 (brightness is proportional to this)."""
        return self.exposure_us * 10 ** (self.gain / 200.0)


@dataclass(frozen=True)
class AutoExposurePolicy:
    percentile: float = 99.0
    target_fraction: float = 0.70      # of full scale, for the chosen percentile
    tolerance: float = 0.12            # relative error accepted as converged
    base_gain: int = GAIN_HCG
    max_gain: int = GAIN_LOWEST_RN
    min_exposure_us: int = 100
    max_exposure_us: int = 5_000_000
    max_step: float = 16.0             # largest change of effective exposure per iteration
    max_iterations: int = 8

    def split(self, effective_us: float) -> ExposureSettings:
        """Turn an effective (gain-0) exposure into exposure + gain per the policy."""
        base = 10 ** (self.base_gain / 200.0)
        exp = effective_us / base
        if exp > self.max_exposure_us:
            gain = self.base_gain + 200.0 * math.log10(exp / self.max_exposure_us)
            return ExposureSettings(self.max_exposure_us, int(round(min(gain, self.max_gain))))
        if exp < self.min_exposure_us:
            gain = self.base_gain + 200.0 * math.log10(exp / self.min_exposure_us)
            return ExposureSettings(self.min_exposure_us, int(round(max(gain, 0))))
        return ExposureSettings(int(round(exp)), self.base_gain)


def brightness(frame: np.ndarray, percentile: float) -> Tuple[float, float, float]:
    """(percentile level, mean, saturated fraction), all as fractions of full scale."""
    a = np.asarray(frame)
    full = 255.0 if a.dtype == np.uint8 else 65535.0
    sub = a[::4, ::4].astype(np.float32)
    return (
        float(np.percentile(sub, percentile)) / full,
        float(sub.mean()) / full,
        float(np.mean(sub >= full * 0.995)),
    )


def next_settings(
    policy: AutoExposurePolicy, cur: ExposureSettings, level: float, saturated: float
) -> ExposureSettings:
    """One control step. `level` is the measured percentile as a fraction of full scale."""
    if saturated > 0.25:
        factor = 1.0 / policy.max_step  # mostly clipped: no usable reading, back off hard
    elif saturated > 0.002 or level >= 0.98:
        factor = 1.0 / 4.0            # partly clipped: the reading understates the light
    elif level <= 1e-4:
        factor = policy.max_step
    else:
        factor = policy.target_fraction / level
    factor = min(max(factor, 1.0 / policy.max_step), policy.max_step)
    return policy.split(cur.effective_us * factor)


@dataclass
class AutoExposureResult:
    settings: ExposureSettings
    level: float
    mean: float
    saturated: float
    converged: bool
    limited: str                       # "" | "max" (too dark at max settings) | "min" (too bright)
    history: List[Dict[str, float]] = field(default_factory=list)


def auto_expose(
    capture: Callable[[ExposureSettings], np.ndarray],
    policy: AutoExposurePolicy = AutoExposurePolicy(),
    start: ExposureSettings = ExposureSettings(100_000, GAIN_HCG),
    log: Callable[[str], None] = lambda _msg: None,
):
    """Iterate capture -> measure -> adjust. Returns (result, last frame)."""
    cur = start
    history: List[Dict[str, float]] = []
    frame = None
    for _ in range(policy.max_iterations):
        frame = capture(cur)
        level, mean, sat = brightness(frame, policy.percentile)
        history.append({"exposure_us": cur.exposure_us, "gain": cur.gain,
                        "level": level, "mean": mean, "saturated": sat})
        log(f"exp={cur.exposure_us / 1e6:9.4f}s gain={cur.gain:3d}  "
            f"p{policy.percentile:g}={level:6.1%} mean={mean:6.1%} sat={sat:.2%}")
        ok = sat <= 0.002 and abs(level / policy.target_fraction - 1.0) <= policy.tolerance
        nxt = next_settings(policy, cur, level, sat)
        if ok:
            return AutoExposureResult(cur, level, mean, sat, True, "", history), frame
        if nxt == cur:
            limited = "max" if level < policy.target_fraction else "min"
            return AutoExposureResult(cur, level, mean, sat, False, limited, history), frame
        cur = nxt
    last = history[-1]
    measured = ExposureSettings(int(last["exposure_us"]), int(last["gain"]))
    return AutoExposureResult(measured, last["level"], last["mean"], last["saturated"], False, "", history), frame
