"""CLI: python -m fluorcam_camera grab-mean"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from fluorcam_camera.mean import frame_stats, save_preview_png
from fluorcam_camera.playerone_sdk import SdkError, SdkMissingError


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fluorcam_camera", description="FluorCam camera smoke tests")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("grab-mean", help="Grab one frame and print mean intensity (mono)")
    g.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    g.add_argument("--exposure-us", type=int, default=50_000, help="Exposure in microseconds")
    g.add_argument("--gain", type=int, default=100, help="Gain")
    g.add_argument("--timeout-ms", type=int, default=None, help="Capture timeout (default exposure+2s)")
    g.add_argument("--max-side", type=int, default=None, help="Optional max width/height for a smaller ROI")
    g.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    g.add_argument("--save", type=Path, default=None, help="Optional preview PNG path")
    g.add_argument("--json", action="store_true", help="Print stats as JSON")
    return p


def cmd_grab_mean(args: argparse.Namespace) -> int:
    from fluorcam_camera.grab import grab_frame

    try:
        result = grab_frame(
            index=args.index,
            exposure_us=args.exposure_us,
            gain=args.gain,
            timeout_ms=args.timeout_ms,
            lib_path=args.lib,
            max_side=args.max_side,
        )
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (SdkError, RuntimeError, TimeoutError, OSError) as exc:
        print(f"grab failed: {exc}", file=sys.stderr)
        return 1

    stats = frame_stats(result.frame)
    if args.save is not None:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        save_preview_png(result.frame, str(args.save))

    payload = {
        "model": result.model,
        "camera_id": result.camera_id,
        "exposure_us": result.exposure_us,
        "gain": result.gain,
        **stats.as_dict(),
        "note": "Uranus-M PRO is mono; mean_r/g/b are the same as mean intensity",
    }
    if args.save is not None:
        payload["saved"] = str(args.save)

    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(
            f"{result.model}: shape={stats.shape} dtype={stats.dtype} "
            f"mean={stats.mean:.4f} std={stats.std:.4f} "
            f"mean_rgb=({stats.mean_rgb[0]:.4f}, {stats.mean_rgb[1]:.4f}, {stats.mean_rgb[2]:.4f})"
        )
        if args.save is not None:
            print(f"saved preview: {args.save}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    if args.cmd == "grab-mean":
        return cmd_grab_mean(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
