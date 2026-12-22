"""Capture one frame from the Player One camera via the vendor C SDK."""

from __future__ import annotations

import time
from ctypes import c_int, c_long, c_ubyte
from dataclasses import dataclass
from typing import Optional

import numpy as np

from fluorcam_camera.playerone_sdk import (
    POA_EXPOSURE,
    POA_FALSE,
    POA_GAIN,
    POA_OFFSET,
    POA_RAW8,
    POA_RAW16,
    POA_TRUE,
    POACameraProperties,
    POAConfigValue,
    SdkMissingError,
    _bind,
    check,
    load_library,
)


@dataclass(frozen=True)
class GrabResult:
    frame: np.ndarray
    model: str
    camera_id: int
    exposure_us: int
    gain: int


def sdk_available(lib_path: Optional[str] = None) -> bool:
    try:
        load_library(lib_path)
        return True
    except SdkMissingError:
        return False


def grab_frame(
    *,
    index: int = 0,
    exposure_us: int = 50_000,
    gain: int = 100,
    timeout_ms: Optional[int] = None,
    lib_path: Optional[str] = None,
    max_side: Optional[int] = None,
    offset: Optional[int] = None,
    raw16: bool = False,
) -> GrabResult:
    """Open camera `index`, snap one frame, close.

    Returns HxW uint8 (RAW8) or uint16 (RAW16) array. `offset` sets the black
    level; None leaves the camera's current value.
    """
    lib = load_library(lib_path)
    _bind(lib)

    count = int(lib.POAGetCameraCount())
    if count <= 0:
        raise RuntimeError("no Player One camera detected (POAGetCameraCount == 0); check USB / udev")
    if index < 0 or index >= count:
        raise RuntimeError(f"camera index {index} out of range [0, {count})")

    props = POACameraProperties()
    check(lib.POAGetCameraProperties(index, props), "POAGetCameraProperties")
    cam_id = int(props.cameraID)
    model = props.cameraModelName.decode("utf-8", errors="replace").rstrip("\x00")

    check(lib.POAOpenCamera(cam_id), "POAOpenCamera")
    try:
        check(lib.POAInitCamera(cam_id), "POAInitCamera")
        fmt = POA_RAW16 if raw16 else POA_RAW8
        check(lib.POASetImageFormat(cam_id, fmt), "POASetImageFormat")

        width, height = int(props.maxWidth), int(props.maxHeight)
        if max_side is not None and max_side > 0:
            width = min(width, max_side - (max_side % 4))
            height = min(height, max_side - (max_side % 2))
            if width < 4:
                width = 4
            if height < 2:
                height = 2
        check(lib.POASetImageSize(cam_id, width, height), "POASetImageSize")
        w_out = c_int()
        h_out = c_int()
        check(lib.POAGetImageSize(cam_id, w_out, h_out), "POAGetImageSize")
        width, height = int(w_out.value), int(h_out.value)

        exp = POAConfigValue()
        exp.intValue = int(exposure_us)
        check(lib.POASetConfig(cam_id, POA_EXPOSURE, exp, POA_FALSE), "POASetConfig(EXPOSURE)")
        gval = POAConfigValue()
        gval.intValue = int(gain)
        check(lib.POASetConfig(cam_id, POA_GAIN, gval, POA_FALSE), "POASetConfig(GAIN)")
        if offset is not None:
            oval = POAConfigValue()
            oval.intValue = int(offset)
            check(lib.POASetConfig(cam_id, POA_OFFSET, oval, POA_FALSE), "POASetConfig(OFFSET)")

        check(lib.POAStartExposure(cam_id, POA_TRUE), "POAStartExposure")
        try:
            wait_ms = timeout_ms if timeout_ms is not None else int(exposure_us / 1000) + 2000
            deadline = time.monotonic() + wait_ms / 1000.0
            ready = c_int(POA_FALSE)
            while time.monotonic() < deadline:
                check(lib.POAImageReady(cam_id, ready), "POAImageReady")
                if ready.value == POA_TRUE:
                    break
                time.sleep(0.01)
            else:
                raise TimeoutError(f"exposure not ready within {wait_ms} ms")

            dtype = np.dtype("<u2") if raw16 else np.dtype(np.uint8)
            nbytes = width * height * dtype.itemsize
            buf = (c_ubyte * nbytes)()
            check(
                lib.POAGetImageData(cam_id, buf, c_long(nbytes), wait_ms),
                "POAGetImageData",
            )
            frame = np.frombuffer(buf, dtype=dtype).reshape((height, width)).astype(dtype.newbyteorder("="))
        finally:
            lib.POAStopExposure(cam_id)

        return GrabResult(
            frame=frame,
            model=model,
            camera_id=cam_id,
            exposure_us=int(exposure_us),
            gain=int(gain),
        )
    finally:
        lib.POACloseCamera(cam_id)
