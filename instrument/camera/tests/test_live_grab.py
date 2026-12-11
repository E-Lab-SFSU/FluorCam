"""Optional live grab. On the gateway: pytest -m live"""

from __future__ import annotations

import os

import pytest

from fluorcam_camera.grab import grab_frame, sdk_available
from fluorcam_camera.mean import frame_stats

pytestmark = pytest.mark.live


def test_live_grab_mean():
    if not sdk_available(os.environ.get("PLAYERONE_SDK_LIB")):
        pytest.skip("Player One SDK library not found")
    result = grab_frame(
        exposure_us=int(os.environ.get("FLUORCAM_CAMERA_EXPOSURE_US", "50000")),
        gain=int(os.environ.get("FLUORCAM_CAMERA_GAIN", "100")),
        max_side=int(os.environ["FLUORCAM_CAMERA_MAX_SIDE"]) if os.environ.get("FLUORCAM_CAMERA_MAX_SIDE") else 512,
        lib_path=os.environ.get("PLAYERONE_SDK_LIB"),
    )
    stats = frame_stats(result.frame)
    assert result.frame.ndim == 2
    assert result.frame.size > 0
    assert 0.0 <= stats.mean <= 255.0
