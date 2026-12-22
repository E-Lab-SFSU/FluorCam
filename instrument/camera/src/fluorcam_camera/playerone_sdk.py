"""Minimal ctypes bindings for Player One Camera SDK (libPlayerOneCamera.so)."""

from __future__ import annotations

import ctypes
import os
from ctypes import POINTER, Structure, Union, c_char, c_double, c_int, c_long, c_ubyte
from pathlib import Path
from typing import List, Optional

POA_OK = 0
POA_TRUE = 1
POA_FALSE = 0

POA_RAW8 = 0
POA_RAW16 = 1
POA_RGB24 = 2
POA_MONO8 = 3
POA_END = -1

POA_EXPOSURE = 0
POA_GAIN = 1
POA_OFFSET = 7


class POAConfigValue(Union):
    _fields_ = [
        ("intValue", c_long),
        ("floatValue", c_double),
        ("boolValue", c_int),
    ]


class POACameraProperties(Structure):
    _fields_ = [
        ("cameraModelName", c_char * 256),
        ("userCustomID", c_char * 16),
        ("cameraID", c_int),
        ("maxWidth", c_int),
        ("maxHeight", c_int),
        ("bitDepth", c_int),
        ("isColorCamera", c_int),
        ("isHasST4Port", c_int),
        ("isHasCooler", c_int),
        ("isUSB3Speed", c_int),
        ("bayerPattern", c_int),
        ("pixelSize", c_double),
        ("SN", c_char * 64),
        ("sensorModelName", c_char * 32),
        ("localPath", c_char * 256),
        ("bins", c_int * 8),
        ("imgFormats", c_int * 8),
        ("reserved", c_char * 256),
    ]


class SdkMissingError(RuntimeError):
    """Raised when libPlayerOneCamera cannot be loaded."""


class SdkError(RuntimeError):
    """Raised when a POA* call returns non-OK."""


def _candidate_lib_paths() -> List[Path]:
    env = os.environ.get("PLAYERONE_SDK_LIB")
    paths: List[Path] = []
    if env:
        paths.append(Path(env).expanduser())
    root = os.environ.get("PLAYERONE_SDK_ROOT")
    if root:
        paths.append(Path(root).expanduser() / "lib" / "libPlayerOneCamera.so")
    paths.extend(
        [
            Path.home() / "fluorcam-data" / "sdk" / "playerone" / "lib" / "libPlayerOneCamera.so",
            Path("/usr/local/lib/libPlayerOneCamera.so"),
            Path("/usr/lib/libPlayerOneCamera.so"),
            Path("/usr/lib/aarch64-linux-gnu/libPlayerOneCamera.so"),
            Path("/usr/lib/x86_64-linux-gnu/libPlayerOneCamera.so"),
            Path.home() / "PlayerOne_Camera_SDK" / "lib" / "arm64" / "libPlayerOneCamera.so",
            Path.home() / "PlayerOne_Camera_SDK" / "lib" / "x64" / "libPlayerOneCamera.so",
        ]
    )
    # Also try bare soname via loader path
    return paths


def load_library(path: Optional[str] = None) -> ctypes.CDLL:
    if path:
        try:
            return ctypes.CDLL(path)
        except OSError as exc:
            raise SdkMissingError(f"cannot load PLAYERONE_SDK_LIB={path}: {exc}") from exc

    errors = []
    for cand in _candidate_lib_paths():
        if not cand.is_file() and cand.name != "libPlayerOneCamera.so":
            # skip missing absolute candidates; still try soname at end
            if cand.is_absolute() and not cand.exists():
                continue
        try:
            if cand.exists():
                return ctypes.CDLL(str(cand))
        except OSError as exc:
            errors.append(f"{cand}: {exc}")

    try:
        return ctypes.CDLL("libPlayerOneCamera.so")
    except OSError as exc:
        errors.append(str(exc))
        hint = (
            "Player One Camera SDK not found (libPlayerOneCamera.so).\n"
            "On the gateway: bash scripts/install-playerone-sdk.sh\n"
            "then: . ~/fluorcam-data/sdk/playerone/env.sh\n"
            "(or set PLAYERONE_SDK_LIB=/path/to/libPlayerOneCamera.so)\n"
            "See instrument/camera/README.md."
        )
        raise SdkMissingError(hint + ("\nTried: " + "; ".join(errors) if errors else "")) from exc


def _bind(lib: ctypes.CDLL) -> None:
    lib.POAGetCameraCount.restype = c_int
    lib.POAGetCameraCount.argtypes = []

    lib.POAGetCameraProperties.restype = c_int
    lib.POAGetCameraProperties.argtypes = [c_int, POINTER(POACameraProperties)]

    lib.POAOpenCamera.restype = c_int
    lib.POAOpenCamera.argtypes = [c_int]
    lib.POAInitCamera.restype = c_int
    lib.POAInitCamera.argtypes = [c_int]
    lib.POACloseCamera.restype = c_int
    lib.POACloseCamera.argtypes = [c_int]

    lib.POASetImageFormat.restype = c_int
    lib.POASetImageFormat.argtypes = [c_int, c_int]
    lib.POASetImageSize.restype = c_int
    lib.POASetImageSize.argtypes = [c_int, c_int, c_int]
    lib.POAGetImageSize.restype = c_int
    lib.POAGetImageSize.argtypes = [c_int, POINTER(c_int), POINTER(c_int)]

    lib.POASetConfig.restype = c_int
    lib.POASetConfig.argtypes = [c_int, c_int, POAConfigValue, c_int]

    lib.POAStartExposure.restype = c_int
    lib.POAStartExposure.argtypes = [c_int, c_int]
    lib.POAStopExposure.restype = c_int
    lib.POAStopExposure.argtypes = [c_int]
    lib.POAImageReady.restype = c_int
    lib.POAImageReady.argtypes = [c_int, POINTER(c_int)]
    lib.POAGetImageData.restype = c_int
    lib.POAGetImageData.argtypes = [c_int, POINTER(c_ubyte), c_long, c_int]


def check(code: int, what: str) -> None:
    if code != POA_OK:
        raise SdkError(f"{what} failed with POA error code {code}")
