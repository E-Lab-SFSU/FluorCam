"""CLI: python -m fluorcam_camera grab-mean | auto-expose | focus-sweep | center-target | mosaic | stitch | read-qr | seek-edges | find-card"""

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
    f.add_argument("--trust-z-homing", action="store_true",
                   help="Use Klipper's Z if homed. Only with a real Z stop: today any G28 marks Z homed at 0")
    f.add_argument("--accel", type=float, default=500.0,
                   help="Acceleration cap in mm/s^2 for the run, restored at the end (default 500; 0 keeps it)")
    add_exposure_args(f, "Exposure stays fixed for the whole sweep so frames are comparable.")

    c = sub.add_parser(
        "center-target",
        help="Move the gantry in X/Y until the Siemens star is centred in the frame (never homes Z)",
        description=(
            "Finds the star centre, calibrates with two small moves (+X, +Y), then moves to centre it. "
            "Never commands Z. --envelope-mm bounds every move around the start (or --goto) point. "
            "--home-xy homes X/Y with exactly 'G28 X Y' first and reports the target's absolute XY. "
            "Always ends with M84 (any G28 marks Z homed at 0, which is false). "
            "Requires the nozzle heater target to be 0."
        ),
    )
    c.add_argument("--envelope-mm", type=float, default=15.0, help="Max X/Y offset from the start point (default 15)")
    c.add_argument("--home-xy", action="store_true",
                   help="Home X/Y (exactly G28 X Y), then return to the start point or --goto")
    c.add_argument("--goto", type=float, nargs=2, metavar=("X", "Y"), default=None,
                   help="With --home-xy: absolute XY to start from (e.g. a stored card position)")
    c.add_argument("--calibration", type=Path, default=None,
                   help="summary.json from an earlier run: reuse its px/mm instead of calibrating")
    c.add_argument("--cal-mm", type=float, default=2.0, help="Calibration move (default 2)")
    c.add_argument("--tolerance-px", type=float, default=10.0, help="Stop when within this (default 10)")
    c.add_argument("--max-step-mm", type=float, default=10.0, help="Refuse larger single corrections (default 10)")
    c.add_argument("--feed-mm-s", type=float, default=10.0, help="XY speed for centring (default 10)")
    c.add_argument("--travel-feed-mm-s", type=float, default=50.0, help="XY speed after homing (default 50)")
    c.add_argument("--settle-s", type=float, default=1.0, help="Wait after each move (default 1)")
    c.add_argument("--exposure-us", type=int, default=None, help="Fixed exposure; omit to auto-expose first")
    c.add_argument("--gain", type=int, default=None, help="Fixed gain (default 210 with --exposure-us)")
    c.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    c.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    c.add_argument("--moonraker", type=str, default=None, help="Moonraker URL (default gantry on the link)")
    c.add_argument("--out", type=Path, required=True, help="Output directory (log, previews, final frame)")
    c.add_argument("--accel", type=float, default=500.0,
                   help="Acceleration cap in mm/s^2 for the run, homing included; restored at the end (default 500; 0 keeps it)")
    add_exposure_args(c, "Exposure is chosen once, before any move.")

    m = sub.add_parser(
        "mosaic",
        help="Capture a grid of tiles over the card with X/Y moves (never commands Z)",
        description=(
            "Covers --width-mm x --height-mm (gantry X x Y) centred on where the camera is now. "
            "Every tile is approached from -X/-Y, the gantry dwells --settle-s before each frame "
            "and acceleration is lowered for the run. Returns to the start and sends M84. "
            "Stitch afterwards with 'stitch'. Requires the nozzle heater target to be 0."
        ),
    )
    m.add_argument("--width-mm", type=float, required=True, help="Extent to cover along gantry X")
    m.add_argument("--height-mm", type=float, required=True, help="Extent to cover along gantry Y")
    m.add_argument("--calibration", type=Path, required=True,
                   help="JSON with J_mosaic or J_px_per_mm to lay out the grid "
                        "(prefer a mosaic's stitch.json; center-target's summary.json also works)")
    m.add_argument("--overlap", type=float, default=0.30, help="Minimum tile overlap (default 0.30)")
    m.add_argument("--max-envelope-mm", type=float, default=30.0,
                   help="Refuse plans reaching further than this from the start (default 30)")
    m.add_argument("--backlash-mm", type=float, default=0.5, help="Approach offset in -X/-Y (default 0.5)")
    m.add_argument("--home-xy", action="store_true", help="Home X/Y (exactly G28 X Y) first; needs --goto")
    m.add_argument("--goto", type=float, nargs=2, metavar=("X", "Y"), default=None,
                   help="With --home-xy: absolute XY of the mosaic centre")
    m.add_argument("--feed-mm-s", type=float, default=10.0, help="XY speed between tiles (default 10)")
    m.add_argument("--travel-feed-mm-s", type=float, default=30.0, help="XY speed after homing (default 30)")
    m.add_argument("--accel", type=float, default=500.0,
                   help="Acceleration in mm/s^2 for the run, restored at the end (default 500; 0 keeps it)")
    m.add_argument("--settle-s", type=float, default=5.0,
                   help="Dwell after each move before the frame; the camera mount rings (default 5)")
    m.add_argument("--exposure-us", type=int, default=None, help="Fixed exposure; omit to auto-expose first")
    m.add_argument("--gain", type=int, default=None, help="Fixed gain (default 210 with --exposure-us)")
    m.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    m.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    m.add_argument("--moonraker", type=str, default=None, help="Moonraker URL (default gantry on the link)")
    m.add_argument("--dry-run", action="store_true", help="Print the plan and exit (no camera, no motion)")
    m.add_argument("--frame-hw", type=int, nargs=2, default=[2180, 3856], metavar=("H", "W"),
                   help="Frame size for planning (default IMX585 full frame 2180 3856)")
    m.add_argument("--out", type=Path, required=True, help="Output directory (tiles, tiles.json)")
    add_exposure_args(m, "Exposure is chosen once, before any move, and held for every tile.")

    s = sub.add_parser("stitch", help="Stitch a mosaic directory and measure the card (needs OpenCV)")
    s.add_argument("tiles", type=Path, help="Directory written by 'mosaic' (holds tiles.json)")
    s.add_argument("--out", type=Path, default=None, help="Output directory (default <tiles>/stitch)")
    s.add_argument("--scale", type=float, default=0.5, help="Composite scale vs. tile pixels (default 0.5)")
    s.add_argument("--card", choices=["auto", "light", "dark"], default="auto",
                   help="Card brighter or darker than the bed (default auto)")
    s.add_argument("--expect-mm", type=float, nargs=2, default=None, metavar=("A", "B"),
                   help="Nominal card size (e.g. from its QR code) to validate against")
    s.add_argument("--black", type=float, default=0.0, help="Black level to subtract before gain matching")
    s.add_argument("--min-response", type=float, default=0.08, help="Phase-correlation acceptance (default 0.08)")
    s.add_argument("--no-measure", action="store_true", help="Stitch only")

    e = sub.add_parser(
        "seek-edges",
        help="Home X/Y, centre on the star, then find the card's edges and corners in absolute XY (never Z)",
        description=(
            "Homes with exactly 'G28 X Y' (acceleration capped), goes to --goto, centres on the star, "
            "then steps outward along +X, -X, +Y and -Y until the card edge appears or the gantry limit "
            "(minus --margin-mm) is reached. Visits the corners that are in reach. Returns to the star, "
            "restores acceleration and sends M84. Requires the nozzle heater target to be 0."
        ),
    )
    e.add_argument("--goto", type=float, nargs=2, metavar=("X", "Y"), required=True,
                   help="Absolute XY of the star after homing (e.g. 220.98 319.86)")
    e.add_argument("--calibration", type=Path, required=True,
                   help="JSON with J_px_per_mm or J_mosaic (prefer a mosaic's stitch.json)")
    e.add_argument("--margin-mm", type=float, default=3.0, help="Stay this far inside the XY range (default 3)")
    e.add_argument("--step-frac", type=float, default=0.4, help="Step as a fraction of the field (default 0.4)")
    e.add_argument("--backlash-mm", type=float, default=0.5, help="Approach offset in -X/-Y (default 0.5)")
    e.add_argument("--feed-mm-s", type=float, default=10.0, help="XY speed (default 10)")
    e.add_argument("--travel-feed-mm-s", type=float, default=30.0, help="XY speed after homing (default 30)")
    e.add_argument("--accel", type=float, default=500.0,
                   help="Acceleration cap in mm/s^2, homing included; restored at the end (default 500)")
    e.add_argument("--settle-s", type=float, default=5.0, help="Dwell after each move (default 5)")
    e.add_argument("--exposure-us", type=int, default=None, help="Fixed exposure; omit to auto-expose first")
    e.add_argument("--gain", type=int, default=None, help="Fixed gain (default 210 with --exposure-us)")
    e.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    e.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    e.add_argument("--moonraker", type=str, default=None, help="Moonraker URL (default gantry on the link)")
    e.add_argument("--out", type=Path, required=True, help="Output directory (frames, summary.json)")
    add_exposure_args(e, "Exposure is chosen once, before any move, and held for every frame.")

    fc = sub.add_parser(
        "find-card",
        help="Home X/Y, search the whole bed for the card, report its centre in absolute XY (never Z)",
        description=(
            "Homes with exactly 'G28 X Y' (acceleration capped), then takes one frame at each point of a "
            "grid over the reachable bed (minus --margin-mm), spaced so the card always lands in some "
            "frame. Bright cells on a 1 mm bed map give the card's centre; a local grid around it refines "
            "that. With --center, it then centres on the star from there. Restores acceleration and sends "
            "M84. Requires the nozzle heater target to be 0."
        ),
    )
    fc.add_argument("--calibration", type=Path, required=True,
                    help="JSON with J_px_per_mm or J_mosaic (prefer a mosaic's stitch.json)")
    fc.add_argument("--step-x-mm", type=float, default=80.0, help="Coarse grid step in X (default 80)")
    fc.add_argument("--step-y-mm", type=float, default=60.0, help="Coarse grid step in Y (default 60)")
    fc.add_argument("--margin-mm", type=float, default=3.0, help="Stay this far inside the XY range (default 3)")
    fc.add_argument("--contrast", type=float, default=3.0,
                    help="Card pixels are this many bed levels above black (default 3)")
    fc.add_argument("--card-mm", type=float, default=63.3,
                    help="Card size (longer side) to size the refine grid (default 63.3, the FocusCard)")
    fc.add_argument("--no-refine", action="store_true", help="Skip the local grid around the first estimate")
    fc.add_argument("--center", type=int, nargs="?", const=1, default=0, metavar="N",
                    help="Then centre on the star of card N (1 = largest; default 1 when given without N)")
    fc.add_argument("--max-step-mm", type=float, default=10.0,
                    help="With --center: refuse single corrections larger than this (default 10)")
    fc.add_argument("--feed-mm-s", type=float, default=30.0, help="XY speed (default 30)")
    fc.add_argument("--travel-feed-mm-s", type=float, default=30.0, help="XY speed after homing (default 30)")
    fc.add_argument("--accel", type=float, default=500.0,
                    help="Acceleration cap in mm/s^2, homing included; restored at the end (default 500)")
    fc.add_argument("--settle-s", type=float, default=1.5, help="Dwell after each move (default 1.5)")
    fc.add_argument("--exposure-us", type=int, default=None, help="Fixed exposure; omit to auto-expose first")
    fc.add_argument("--gain", type=int, default=None, help="Fixed gain (default 210 with --exposure-us)")
    fc.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    fc.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    fc.add_argument("--moonraker", type=str, default=None, help="Moonraker URL (default gantry on the link)")
    fc.add_argument("--out", type=Path, required=True, help="Output directory (previews, map.png, summary.json)")
    add_exposure_args(fc, "Exposure is chosen once, before any move, and held for every frame.")

    q = sub.add_parser("read-qr", help="Decode QR codes from image files or a live frame (needs OpenCV)")
    q.add_argument("--image", type=Path, nargs="+", default=None,
                   help="Image files (e.g. a phone photo of the card back); omit to grab a live frame")
    q.add_argument("--save", type=Path, default=None, help="Live mode: save the frame here")
    q.add_argument("--exposure-us", type=int, default=None, help="Live mode: fixed exposure; omit to auto-expose")
    q.add_argument("--gain", type=int, default=None, help="Live mode: fixed gain (default 210 with --exposure-us)")
    q.add_argument("--index", type=int, default=0, help="Camera index (default 0)")
    q.add_argument("--lib", type=str, default=None, help="Path to libPlayerOneCamera.so (or PLAYERONE_SDK_LIB)")
    add_exposure_args(q, "Prints JSON with the decoded text and any dimensions found in it.")
    return p


def resolve_exposure(args: argparse.Namespace, log) -> dict:
    """Exposure, gain and offset for a run: fixed from the flags, or auto-exposed once."""
    from fluorcam_camera.exposure import offset_for_gain

    if args.exposure_us is None:
        res, off, _ = run_auto_expose(args, log)
        exp = dict(exposure_us=res.settings.exposure_us, gain=res.settings.gain, offset=off)
    else:
        gain = args.gain if args.gain is not None else 210
        off = args.offset if args.offset is not None else offset_for_gain(gain)
        exp = dict(exposure_us=args.exposure_us, gain=gain, offset=off)
    log(f"exposure {exp['exposure_us'] / 1e6:.4f} s, gain {exp['gain']}, offset {exp['offset']}")
    return exp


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


def apply_accel(limit, log) -> None:
    prev = limit.apply()
    if prev is not None:
        log(f"acceleration {prev:.0f} -> {limit.accel:.0f} mm/s^2 for the run")


def restore_accel(limit) -> int:
    """Put the acceleration back. Returns 1 if that failed, so the run's exit code says so."""
    try:
        limit.restore()
    except Exception as exc:  # noqa: BLE001
        print(f"restoring acceleration failed: {exc}; it stays capped until Klipper restarts", file=sys.stderr)
        return 1
    return 0


def cmd_focus_sweep(args: argparse.Namespace) -> int:
    import csv

    from PIL import Image

    from fluorcam_camera.focus import SweepPlan, fit_peak, run_sweep, sharpness
    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, ZStage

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
        trust_z_homing=args.trust_z_homing,
    )
    accel = AccelLimit(stage.t, args.accel)
    rows = []
    last = {}

    def log(msg: str) -> None:
        print(msg, flush=True)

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
        exp.update(resolve_exposure(args, log))
        apply_accel(accel, log)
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
        rc = restore_accel(accel)          # always: even after a failure or "not found"
        code = code or rc
        try:
            stage.release()
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
        print(f"camera left at dz={stage.dz:+.2f} mm from the start", flush=True)
    return code


def cmd_center_target(args: argparse.Namespace) -> int:
    import numpy as np
    from PIL import Image

    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, XYStage
    from fluorcam_camera.target import CenteringPlan, frame_offset, run_centering

    if args.goto is not None and not args.home_xy:
        print("--goto needs --home-xy: XY positions only mean something after homing", file=sys.stderr)
        return 2
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    plan = CenteringPlan(cal_mm=args.cal_mm, tolerance_px=args.tolerance_px, max_step_mm=args.max_step_mm)
    J = None
    if args.calibration is not None:
        J = np.array(json.loads(args.calibration.read_text())["J_px_per_mm"], dtype=float)
    stage = XYStage(MoonrakerHttp(args.moonraker or DEFAULT_MOONRAKER), envelope_mm=args.envelope_mm,
                    feed_mm_s=args.feed_mm_s, travel_feed_mm_s=args.travel_feed_mm_s, settle_s=args.settle_s)
    accel = AccelLimit(stage.t, args.accel)
    exp = {}
    last = {}

    def log(msg: str) -> None:
        print(msg, flush=True)

    def measure(tag: str):
        r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                       offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        last["frame"] = r.frame
        preview = Image.fromarray(to8(r.frame))
        preview.thumbnail((960, 960))
        preview.save(out / f"{len(list(out.glob('[0-9][0-9]_*.png'))) + 1:02d}_{tag}.png")
        return frame_offset(r.frame)

    code = 0
    result = None
    try:
        exp.update(resolve_exposure(args, log))
        apply_accel(accel, log)                    # before homing: G28 X Y uses it too
        stage.start(home=args.home_xy, goto=tuple(args.goto) if args.goto else None)
        if stage.homing_travel_mm is not None:
            log(f"homed X/Y; homing travel ({stage.homing_travel_mm[0]:+.3f}, {stage.homing_travel_mm[1]:+.3f}) mm; "
                f"start point X={stage.center[0]:.3f} Y={stage.center[1]:.3f}")
        result = run_centering(plan, stage.move, measure, J=J, log=log)
        Image.fromarray(last["frame"]).save(out / "final_full.png")
        absolute = stage.absolute()
        summary = {
            "converged": result.converged,
            "move_from_start_mm": [round(v, 3) for v in result.position_mm],
            "final_offset_px": [round(v, 2) for v in result.offset_px],
            "target_center_xy": [round(v, 3) for v in absolute] if absolute else None,
            "homed_xy": stage.homed,
            "homing_travel_mm": [round(v, 3) for v in stage.homing_travel_mm] if stage.homing_travel_mm else None,
            "J_px_per_mm": result.J_px_per_mm,
            "scale_um_per_px": round(result.scale_um_per_px, 3),
            **exp,
            "format": "RAW16" if args.raw16 else "RAW8",
        }
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        if not result.converged:
            print("WARNING: star not within tolerance after the last correction", file=sys.stderr)
            code = 1
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        code = 2
    except Exception as exc:  # noqa: BLE001 - always fall through to release
        print(f"center-target aborted: {exc}", file=sys.stderr)
        code = 1
    finally:
        if result is not None:
            (out / "log.json").write_text(json.dumps(result.samples, indent=2) + "\n")
        rc = restore_accel(accel)          # always: even after a failure or "not found"
        code = code or rc
        try:
            stage.release()
            print("motors released (M84)", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
    return code


def cmd_mosaic(args: argparse.Namespace) -> int:
    import time

    import numpy as np
    from PIL import Image

    from fluorcam_camera.focus import sharpness
    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.mosaic import camera_rotation_deg, field_mm, plan_tiles, run_capture
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, XYStage

    if args.home_xy != (args.goto is not None):
        print("--home-xy and --goto go together: the mosaic centre must be known after homing", file=sys.stderr)
        return 2
    cal = json.loads(args.calibration.read_text())
    J = np.array(cal.get("J_mosaic") or cal["J_px_per_mm"], dtype=float)
    frame_hw = tuple(args.frame_hw)
    tiles = plan_tiles(J, frame_hw, args.width_mm, args.height_mm, args.overlap)
    reach = max(max(abs(t["dx_mm"]), abs(t["dy_mm"])) for t in tiles) + args.backlash_mm
    fx, fy = field_mm(J, frame_hw)
    rows = 1 + max(t["row"] for t in tiles)
    cols = 1 + max(t["col"] for t in tiles)
    print(f"plan: {cols} x {rows} = {len(tiles)} tiles, field {fx:.1f} x {fy:.1f} mm, "
          f"reach +/-{reach:.2f} mm, camera rotation {camera_rotation_deg(J):+.2f} deg", flush=True)
    if reach > args.max_envelope_mm:
        print(f"plan reaches {reach:.1f} mm from the start, over --max-envelope-mm {args.max_envelope_mm}",
              file=sys.stderr)
        return 2
    if args.dry_run:
        print(json.dumps(tiles, indent=2))
        return 0

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    t = MoonrakerHttp(args.moonraker or DEFAULT_MOONRAKER)
    stage = XYStage(t, envelope_mm=reach + 1e-6, feed_mm_s=args.feed_mm_s,
                    travel_feed_mm_s=args.travel_feed_mm_s, settle_s=args.settle_s)
    accel = AccelLimit(t, args.accel)
    exp = {}
    records = []

    def log(msg: str) -> None:
        print(msg, flush=True)

    def grab(tile):
        r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                       offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        name = f"tile_r{tile['row']:02d}_c{tile['col']:02d}.png"
        Image.fromarray(r.frame).save(out / name)            # 8- or 16-bit PNG
        s, mean = sharpness(r.frame)
        return {"file": name, "t": round(time.time(), 2), "mean": round(mean, 2), "sharpness": round(s, 5)}

    code = 0
    try:
        exp.update(resolve_exposure(args, log))
        apply_accel(accel, log)                    # before homing: G28 X Y uses it too
        stage.start(home=args.home_xy, goto=tuple(args.goto) if args.goto else None)
        records = run_capture(tiles, stage.move, grab, backlash_mm=args.backlash_mm, log=log)
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        code = 2
    except Exception as exc:  # noqa: BLE001 - always fall through to release
        print(f"mosaic aborted after {len(records)} tiles: {exc}", file=sys.stderr)
        code = 1
    finally:
        meta = {
            "J_px_per_mm": J.tolist(), "calibration": str(args.calibration), "frame_hw": list(frame_hw),
            "width_mm": args.width_mm, "height_mm": args.height_mm, "overlap": args.overlap,
            "backlash_mm": args.backlash_mm, "settle_s": args.settle_s, "accel": args.accel,
            "center_xy": list(stage.center) if stage.homed and stage.center else None,
            **exp, "format": "RAW16" if args.raw16 else "RAW8",
            "complete": len(records) == len(tiles), "tiles": records,
        }
        (out / "tiles.json").write_text(json.dumps(meta, indent=2) + "\n")
        rc = restore_accel(accel)          # always: even after a failure or "not found"
        code = code or rc
        try:
            stage.release()
            print("motors released (M84)", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
    if records:
        sh = np.array([r["sharpness"] for r in records])
        print(f"{len(records)} tiles; sharpness median {np.median(sh):.4g}, min {sh.min():.4g}", flush=True)
    return code


def cmd_stitch(args: argparse.Namespace) -> int:
    import numpy as np
    from PIL import Image, ImageDraw

    from fluorcam_camera.mosaic import (camera_rotation_deg, compare_dimensions, composite, measure_card,
                                        stitch_tiles, to_u8)

    meta = json.loads((args.tiles / "tiles.json").read_text())
    tiles = meta["tiles"]
    if len(tiles) < 2:
        print("need at least two tiles", file=sys.stderr)
        return 2
    out: Path = args.out or (args.tiles / "stitch")
    out.mkdir(parents=True, exist_ok=True)
    frames = [np.asarray(Image.open(args.tiles / t["file"])) for t in tiles]
    J0 = np.array(meta["J_px_per_mm"], dtype=float)
    res = stitch_tiles(tiles, frames, J0, min_response=args.min_response, black=args.black)
    used = [p for p in res.pairs if p["used"]]
    print(f"{len(used)}/{len(res.pairs)} overlaps matched", flush=True)

    J = res.J_fit if res.J_fit is not None else J0
    summary = {
        "tiles": len(tiles), "pairs_used": len(used), "pairs": len(res.pairs),
        "J_calibration": J0.round(4).tolist(),
        "J_mosaic": res.J_fit.round(4).tolist() if res.J_fit is not None else None,
        "px_per_mm_x": round(float(np.linalg.norm(J[:, 0])), 4),
        "px_per_mm_y": round(float(np.linalg.norm(J[:, 1])), 4),
        "xy_scale_ratio": round(float(np.linalg.norm(J[:, 0]) / np.linalg.norm(J[:, 1])), 5),
        "axis_skew_deg": round(float(np.degrees(np.arccos(abs(J[:, 0] @ J[:, 1]) / (
            np.linalg.norm(J[:, 0]) * np.linalg.norm(J[:, 1]))))) - 90.0, 4),
        "rotation_deg": {"calibration": round(camera_rotation_deg(J0), 3), "mosaic": round(camera_rotation_deg(J), 3)},
        "stage_scatter_rms_px": round(res.fit_rms_px, 3) if res.fit_rms_px is not None else None,
        "max_pair_correction_px": max((float(np.hypot(*p["correction_px"])) for p in used), default=None),
        "gains": [round(float(g), 4) for g in res.gains],
        "tile_sharpness": [t.get("sharpness") for t in tiles],
        "scale": args.scale,
    }
    if res.J_fit is None:
        print("WARNING: too few matched overlaps to refit J; using the calibration", file=sys.stderr)

    img, valid, origin = composite(frames, res.positions_px, res.gains, scale=args.scale, black=args.black)
    summary["composite_origin_px"] = origin.round(3).tolist()
    img8 = to_u8(img, valid)
    Image.fromarray(img8).save(out / "mosaic.png")
    prev = Image.fromarray(img8)
    prev.thumbnail((2000, 2000))
    prev.save(out / "mosaic-preview.png")

    code = 0
    if not args.no_measure:
        try:
            m = measure_card(img, valid, J, args.scale, polarity=args.card)
            summary["card"] = m.__dict__ | {"complete": m.complete}
            if args.expect_mm:
                summary["validation"] = compare_dimensions(m, args.expect_mm)
            k = prev.width / img8.shape[1]
            ov = prev.convert("RGB")
            ImageDraw.Draw(ov).polygon([(x * k, y * k) for x, y in m.corners_px], outline=(255, 40, 40), width=3)
            ov.save(out / "card-outline.png")
            if not m.complete:
                print("WARNING: a card side runs off the mosaic; widen --width-mm/--height-mm", file=sys.stderr)
        except RuntimeError as exc:
            print(f"card measurement failed: {exc}", file=sys.stderr)
            code = 1
    (out / "pairs.json").write_text(json.dumps(res.pairs, indent=2) + "\n")
    (out / "stitch.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("gains", "tile_sharpness")}, indent=2))
    return code


def cmd_seek_edges(args: argparse.Namespace) -> int:
    import numpy as np
    from PIL import Image

    from fluorcam_camera.extent import (DIRECTIONS, bright_threshold, corners_from_edges, field_along_mm,
                                        in_reach, seek_edge)
    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, XYStage
    from fluorcam_camera.target import CenteringPlan, frame_offset, run_centering

    cal = json.loads(args.calibration.read_text())
    J = np.array(cal.get("J_mosaic") or cal["J_px_per_mm"], dtype=float)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    t = MoonrakerHttp(args.moonraker or DEFAULT_MOONRAKER)
    # Envelope is wide: absolute range checks (homed) are what bound the moves here.
    stage = XYStage(t, envelope_mm=200.0, feed_mm_s=args.feed_mm_s,
                    travel_feed_mm_s=args.travel_feed_mm_s, settle_s=args.settle_s)
    accel = AccelLimit(t, args.accel)
    exp = {}
    last = {}
    star_off = np.zeros(2)
    summary: dict = {}

    def log(msg: str) -> None:
        print(msg, flush=True)

    def grab(tag: str):
        r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                       offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        last["frame"] = r.frame
        Image.fromarray(r.frame).save(out / f"{tag}.png")
        return r.frame

    def move_from_star(dx: float, dy: float) -> None:
        stage.move(float(star_off[0] + dx), float(star_off[1] + dy))

    code = 0
    try:
        exp.update(resolve_exposure(args, log))
        apply_accel(accel, log)                    # before homing: G28 X Y uses it too
        stage.start(home=True, goto=tuple(args.goto))
        log(f"homed X/Y; homing travel ({stage.homing_travel_mm[0]:+.3f}, {stage.homing_travel_mm[1]:+.3f}) mm; "
            f"at X={stage.center[0]:.3f} Y={stage.center[1]:.3f}")
        cres = run_centering(CenteringPlan(), stage.move, lambda tag: frame_offset(grab(f"centre_{tag}")),
                             J=J, log=log)
        star_off[:] = cres.position_mm
        star_abs = np.array(stage.center) + star_off
        log(f"star centre at X={star_abs[0]:.3f} Y={star_abs[1]:.3f} (goto was {args.goto[0]:.3f}, {args.goto[1]:.3f})")
        thr = bright_threshold(last["frame"])
        b, m = args.backlash_mm, args.margin_mm
        limits = {
            "+X": (stage.x_range[1] - m) - star_abs[0],
            "-X": star_abs[0] - (stage.x_range[0] + m) - b,
            "+Y": (stage.y_range[1] - m) - star_abs[1],
            "-Y": star_abs[1] - (stage.y_range[0] + m) - b,
        }
        frame_hw = last["frame"].shape
        edges = {}
        for name, u in DIRECTIONS.items():
            step = args.step_frac * field_along_mm(J, frame_hw, u)
            edges[name] = seek_edge(name, move_from_star, grab, J, thr, step, limits[name],
                                    backlash_mm=b, log=log)
        corners = corners_from_edges(edges)
        visited = {}
        if corners:
            for name, (cx, cy) in corners.items():
                ok = bool(in_reach((cx - b, cy - b), limits) and in_reach((cx, cy), limits))
                if ok:
                    move_from_star(cx - b, cy - b)
                    move_from_star(cx, cy)
                    grab(f"corner_{name}")
                visited[name] = {"xy": [round(float(star_abs[0] + cx), 3), round(float(star_abs[1] + cy), 3)],
                                 "in_reach": ok}
                log(f"corner {name}: X={star_abs[0] + cx:.2f} Y={star_abs[1] + cy:.2f} "
                    + ("visited" if ok else "OUT OF REACH"))
        move_from_star(-b, -b)
        move_from_star(0.0, 0.0)

        def edge_abs(r):
            if r.status != "edge":
                return None
            u = np.array(DIRECTIONS[r.direction])
            return round(float((star_abs + u * r.distance_mm) @ np.abs(u)), 3)

        ex = {k: edge_abs(r) for k, r in edges.items()}
        summary = {
            "star_center_xy": star_abs.round(3).tolist(),
            "goto_xy": list(args.goto),
            "homing_travel_mm": [round(v, 3) for v in stage.homing_travel_mm],
            "edges_xy": ex,
            "edge_status": {k: r.status for k, r in edges.items()},
            "reach_mm_from_star": {k: round(v, 2) for k, v in limits.items()},
            "card_width_mm": round(ex["+X"] - ex["-X"], 3) if ex["+X"] is not None and ex["-X"] is not None else None,
            "card_height_mm": round(ex["+Y"] - ex["-Y"], 3) if ex["+Y"] is not None and ex["-Y"] is not None else None,
            "corners": visited or None,
            "J_px_per_mm": J.round(4).tolist(),
            "samples": {k: r.samples for k, r in edges.items()},
            **exp, "format": "RAW16" if args.raw16 else "RAW8",
        }
        print(json.dumps({k: v for k, v in summary.items() if k != "samples"}, indent=2))
        for k, r in edges.items():
            if r.status != "edge":
                print(f"WARNING: card edge {k} is beyond the gantry's reach (camera got {r.last_offset_mm:.1f} mm out)",
                      file=sys.stderr)
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        code = 2
    except Exception as exc:  # noqa: BLE001 - always fall through to release
        print(f"seek-edges aborted: {exc}", file=sys.stderr)
        code = 1
    finally:
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        rc = restore_accel(accel)          # always: even after a failure or "not found"
        code = code or rc
        try:
            stage.release()
            print("motors released (M84)", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
    return code


def cmd_find_card(args: argparse.Namespace) -> int:
    import numpy as np
    from PIL import Image

    from fluorcam_camera.grab import grab_frame
    from fluorcam_camera.search import SearchPlan, run_search
    from fluorcam_camera.stage import DEFAULT_MOONRAKER, AccelLimit, MoonrakerHttp, XYStage
    from fluorcam_camera.target import CenteringPlan, frame_offset, run_centering

    cal = json.loads(args.calibration.read_text())
    J = np.array(cal.get("J_mosaic") or cal["J_px_per_mm"], dtype=float)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    t = MoonrakerHttp(args.moonraker or DEFAULT_MOONRAKER)
    # Envelope is wide: absolute range checks (homed) are what bound the moves here.
    stage = XYStage(t, envelope_mm=500.0, feed_mm_s=args.feed_mm_s,
                    travel_feed_mm_s=args.travel_feed_mm_s, settle_s=args.settle_s)
    plan = SearchPlan(x_range=stage.x_range, y_range=stage.y_range, margin_mm=args.margin_mm,
                      step_x_mm=args.step_x_mm, step_y_mm=args.step_y_mm, contrast=args.contrast,
                      refine=not args.no_refine, card_mm=args.card_mm)
    accel = AccelLimit(t, args.accel)
    exp = {}
    summary: dict = {}

    def log(msg: str) -> None:
        print(msg, flush=True)

    def goto(x: float, y: float) -> None:
        stage.move(x - stage.center[0], y - stage.center[1])

    def grab(tag: str):
        r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                       offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        p = Image.fromarray(to8(r.frame))
        p.thumbnail((480, 480))
        p.save(out / f"{tag}.png")
        return r.frame

    code = 0
    try:
        exp.update(resolve_exposure(args, log))
        apply_accel(accel, log)                    # before homing: G28 X Y uses it too
        stage.start(home=True)
        log(f"homed X/Y; homing travel ({stage.homing_travel_mm[0]:+.3f}, {stage.homing_travel_mm[1]:+.3f}) mm")
        res = run_search(plan, goto, grab, J, log=log)
        summary = {
            "found": res.found,
            "cards": [{"center_xy": [round(v, 2) for v in r.center_xy],
                       "bbox_xy": [round(v, 1) for v in r.bbox_xy],
                       "bbox_size_mm": [round(v, 1) for v in r.size_mm],
                       "area_mm2": round(r.area_mm2)} for r in res.regions],
            "levels": {"black": round(res.black_level, 2), "bed": round(res.bed_level, 2),
                       "threshold": round(res.threshold, 2)},
            "homing_travel_mm": [round(v, 3) for v in stage.homing_travel_mm],
            "J_px_per_mm": J.round(4).tolist(),
            "frames": res.frames,
            **exp, "format": "RAW16" if args.raw16 else "RAW8",
        }
        img = np.where(res.map_card, 255, np.where(res.map_seen, 90, 0)).astype(np.uint8)
        Image.fromarray(img[::-1]).save(out / "map.png")   # +Y up, 1 px per cell
        if not res.found:
            log("no card found on the reachable bed")
            code = 3
        elif args.center:
            if args.center > len(res.regions):
                raise RuntimeError(f"--center {args.center}: only {len(res.regions)} card(s) found")
            cx, cy = res.regions[args.center - 1].center_xy
            goto(cx, cy)
            base = np.array(stage.offset)
            cres = run_centering(CenteringPlan(max_step_mm=args.max_step_mm),
                                 lambda dx, dy: stage.move(float(base[0] + dx), float(base[1] + dy)),
                                 lambda tag: frame_offset(grab(f"centre_{tag}")), J=J, log=log)
            star = np.array([cx, cy]) + np.array(cres.position_mm)
            summary["centered_card"] = args.center
            summary["star_center_xy"] = star.round(3).tolist()
            summary["star_converged"] = cres.converged
            log(f"star centre at X={star[0]:.3f} Y={star[1]:.3f}")
        print(json.dumps({k: v for k, v in summary.items() if k != "frames"}, indent=2))
    except SdkMissingError as exc:
        print(str(exc), file=sys.stderr)
        code = 2
    except Exception as exc:  # noqa: BLE001 - always fall through to release
        print(f"find-card aborted: {exc}", file=sys.stderr)
        code = 1
    finally:
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
        rc = restore_accel(accel)          # always: even after a failure or "not found"
        code = code or rc
        try:
            stage.release()
            print("motors released (M84)", flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f"M84 failed: {exc}", file=sys.stderr)
            code = code or 1
    return code


def cmd_read_qr(args: argparse.Namespace) -> int:
    import numpy as np
    from PIL import Image, ImageOps

    from fluorcam_camera.mosaic import decode_qr, parse_dimensions

    results = []
    if args.image:
        for path in args.image:
            img = np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("L"))
            results.append({"source": str(path), "texts": decode_qr(img)})
    else:
        from fluorcam_camera.grab import grab_frame

        try:
            exp = resolve_exposure(args, lambda m: print(m, file=sys.stderr, flush=True))
            r = grab_frame(index=args.index, exposure_us=exp["exposure_us"], gain=exp["gain"],
                           offset=exp["offset"], raw16=args.raw16, lib_path=args.lib)
        except SdkMissingError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        if args.save is not None:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(r.frame).save(args.save)
        results.append({"source": "camera", "texts": decode_qr(r.frame)})
    for res in results:
        res["dimensions"] = [parse_dimensions(t) for t in res["texts"]]
    print(json.dumps(results, indent=2))
    return 0 if any(r["texts"] for r in results) else 1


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
    if args.cmd == "center-target":
        return cmd_center_target(args)
    if args.cmd == "focus-sweep":
        return cmd_focus_sweep(args)
    if args.cmd == "mosaic":
        return cmd_mosaic(args)
    if args.cmd == "stitch":
        return cmd_stitch(args)
    if args.cmd == "read-qr":
        return cmd_read_qr(args)
    if args.cmd == "seek-edges":
        return cmd_seek_edges(args)
    if args.cmd == "find-card":
        return cmd_find_card(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
