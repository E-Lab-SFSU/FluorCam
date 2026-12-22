"""CLI: python -m fluorcam_camera grab-mean | auto-expose | focus-sweep"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from fluorcam_camera.mean import frame_stats, save_preview_png
from fluorcam_camera.playerone_sdk import SdkError, SdkMissingError


def add_exposure_args(p: argparse.ArgumentParser, auto_help: str) -> None:
    p.add_argument("--offset", type=int, default=None,
                   help="Black-level offset (default: vendor preset for the gain)")
    p.add_argument("--raw16", action="store_true", help="Capture 12-bit data as RAW16 (default RAW8)")
    p.add_argument("--auto-target", type=float, default=0.70,
                   help="Auto exposure: target level as a fraction of full scale (default 0.70)")
    p.add_argument("--auto-percentile", type=float, default=99.0,
                   help="Auto exposure: brightness percentile to control (default 99)")
    p.add_argument("--auto-max-exposure-us", type=int, default=5_000_000,
                   help="Auto exposure: longest exposure before raising gain (default 5 s)")
    p.add_argument("--auto-max-gain", type=int, default=500,
                   help="Auto exposure: highest gain (default 500, lowest read noise)")
    p.epilog = auto_help


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="fluorcam_camera", description="FluorCam camera tools")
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
    g.add_argument("--auto", action="store_true", help="Auto exposure first (ignores --exposure-us/--gain)")
    add_exposure_args(g, "Without --auto, uses --exposure-us/--gain as given.")

    a = sub.add_parser("auto-expose", help="Find exposure/gain for the current light and print them")
    a.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    a.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    a.add_argument("--save", type=Path, default=None, help="Optional preview PNG of the final frame")
    add_exposure_args(a, "Prints JSON with exposure_us, gain, offset and the measured level.")

    f = sub.add_parser(
        "focus-sweep",
        help="Move the gantry in Z and find the sharpest focus on a target (never homes)",
        description=(
            "Z focus sweep relative to where the camera is now. Never homes and never moves X/Y. "
            "--up-mm/--down-mm are a hard envelope: no move outside it is ever sent. "
            "Requires the nozzle heater target to be 0."
        ),
    )
    f.add_argument("--up-mm", type=float, required=True, help="Max travel above the start (Z+)")
    f.add_argument("--down-mm", type=float, required=True, help="Max travel below the start (Z-)")
    f.add_argument("--coarse-mm", type=float, default=10.0, help="Coarse step (default 10)")
    f.add_argument("--fine-mm", type=float, nargs="+", default=[2.0, 0.5], help="Fine steps (default 2 0.5)")
    f.add_argument("--feed-mm-s", type=float, default=5.0, help="Z speed in mm/s (default 5)")
    f.add_argument("--settle-s", type=float, default=1.0, help="Wait after each move (default 1)")
    f.add_argument("--exposure-us", type=int, default=None,
                   help="Fixed exposure; omit to auto-expose once at the start")
    f.add_argument("--gain", type=int, default=None, help="Fixed gain (default 210 with --exposure-us)")
    f.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    f.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    f.add_argument("--moonraker", type=str, default=None, help="Moonraker URL (default gantry on the link)")
    f.add_argument("--out", type=Path, required=True, help="Output directory (log, previews, final frame)")
    add_exposure_args(f, "Exposure stays fixed for the whole sweep so frames are comparable.")
    return p


def policy_from_args(args: argparse.Namespace):
    from fluorcam_camera.exposure import AutoExposurePolicy

    return AutoExposurePolicy(
        percentile=args.auto_percentile,
        target_fraction=args.auto_target,
        max_exposure_us=args.auto_max_exposure_us,
        max_gain=args.auto_max_gain,
    )


def run_auto_expose(args: argparse.Namespace, log=lambda m: print(m, file=sys.stderr, flush=True)):
    """Auto-expose with the CLI options. Returns (AutoExposureResult, offset, last frame)."""
    from fluorcam_camera.exposure import auto_expose, offset_for_gain
    from fluorcam_camera.grab import grab_frame

    def capture(st):
        off = args.offset if args.offset is not None else offset_for_gain(st.gain)
        return grab_frame(index=args.index, exposure_us=st.exposure_us, gain=st.gain,
                          offset=off, raw16=args.raw16, lib_path=args.lib).frame

    res, frame = auto_expose(capture, policy_from_args(args), log=log)
    off = args.offset if args.offset is not None else offset_for_gain(res.settings.gain)
    if not res.converged:
        why = {"max": "too dark even at the longest exposure / highest gain",
               "min": "too bright even at the shortest exposure / lowest gain"}.get(res.limited, "did not converge")
        log(f"WARNING: auto exposure {why}; using the last settings")
    return res, off, frame


def to8(frame):
    import numpy as np

    return (frame >> 8).astype(np.uint8) if frame.dtype != np.uint8 else frame


def cmd_auto_expose(args: argparse.Namespace) -> int:
    try:
        res, off, frame = run_auto_expose(args)
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (SdkError, RuntimeError, TimeoutError, OSError) as exc:
        print(f"auto exposure failed: {exc}", file=sys.stderr)
        return 1
    if args.save is not None:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        save_preview_png(frame, str(args.save))
    print(json.dumps({
        "exposure_us": res.settings.exposure_us,
        "gain": res.settings.gain,
        "offset": off,
        "format": "RAW16" if args.raw16 else "RAW8",
        "level": res.level,
        "percentile": args.auto_percentile,
        "mean": res.mean,
        "saturated": res.saturated,
        "converged": res.converged,
        "limited": res.limited or None,
        "iterations": len(res.history),
    }, indent=2))
    return 0


def cmd_focus_sweep(args: argparse.Namespace) -> int:
    import csv

    from PIL import Image

    from fluorcam_camera.focus import SweepPlan, fit_peak, run_sweep, sharpness
    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, MoonrakerHttp, ZStage

    plan = SweepPlan(
        up_mm=args.up_mm, down_mm=args.down_mm, coarse_mm=args.coarse_mm, fine_mm=tuple(args.fine_mm)
    )
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    stage = ZStage(
        MoonrakerHttp(args.moonraker or DEFAULT_MOONRAKER),
        up_mm=args.up_mm,
        down_mm=args.down_mm,
        feed_mm_s=args.feed_mm_s,
        settle_s=args.settle_s,
    )
    rows = []
    last = {}

    def log(msg: str) -> None:
        print(msg, flush=True)

    from fluorcam_camera.exposure import offset_for_gain

    exp = {}

    def measure(tag: str) -> float:
        r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                       offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        s, m = sharpness(r.frame)
        rows.append({"stage": tag, "dz_mm": round(stage.dz, 3), "sharpness": s, "mean": m})
        preview = Image.fromarray(to8(r.frame))
        preview.thumbnail((960, 960))
        preview.save(out / f"{len(rows):02d}_{tag}_dz{stage.dz:+07.2f}.png")
        last["frame"] = r.frame
        return s

    code = 0
    try:
        if args.exposure_us is None:
            res, off, _ = run_auto_expose(args, log)
            exp.update(exposure_us=res.settings.exposure_us, gain=res.settings.gain, offset=off)
        else:
            gain = args.gain if args.gain is not None else 210
            off = args.offset if args.offset is not None else offset_for_gain(gain)
            exp.update(exposure_us=args.exposure_us, gain=gain, offset=off)
        log(f"exposure {exp['exposure_us'] / 1e6:.4f} s, gain {exp['gain']}, offset {exp['offset']}")
        stage.start()
        result = run_sweep(plan, stage.move, measure, log)
        for row, smp in zip(rows, result.samples):
            row["corrected"] = smp["corrected"]
        final = measure("final")
        Image.fromarray(last["frame"]).save(out / "final_full.png")  # 8- or 16-bit PNG
        summary = {
            "best_dz_mm": result.best_dz_mm,
            "parabola_peak_dz_mm": fit_peak(result.samples),
            "start_sharpness": result.start_sharpness,
            "final_sharpness": final,
            "at_limit": result.at_limit,
            "envelope_mm": [-args.down_mm, args.up_mm],
            **exp,
            "format": "RAW16" if args.raw16 else "RAW8",
        }
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        if result.at_limit:
            print("WARNING: best focus is on the envelope edge; the true peak may lie beyond it", file=sys.stderr)
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        code = 2
    except Exception as exc:  # noqa: BLE001 - always fall through to release
        print(f"focus sweep aborted at dz={stage.dz:+.2f} mm: {exc}", file=sys.stderr)
        code = 1
    finally:
        with open(out / "log.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["stage", "dz_mm", "sharpness", "corrected", "mean"])
            w.writeheader()
            w.writerows(rows)
        try:
            stage.release()
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
        print(f"camera left at dz={stage.dz:+.2f} mm from the start", flush=True)
    return code


def cmd_grab_mean(args: argparse.Namespace) -> int:
    from fluorcam_camera.grab import grab_frame

    try:
        exposure_us, gain, offset = args.exposure_us, args.gain, args.offset
        if args.auto:
            res, offset, _ = run_auto_expose(args)
            exposure_us, gain = res.settings.exposure_us, res.settings.gain
        result = grab_frame(
            index=args.index,
            exposure_us=exposure_us,
            gain=gain,
            timeout_ms=args.timeout_ms,
            lib_path=args.lib,
            max_side=args.max_side,
            offset=offset,
            raw16=args.raw16,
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
    if args.cmd == "auto-expose":
        return cmd_auto_expose(args)
    if args.cmd == "focus-sweep":
        return cmd_focus_sweep(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
