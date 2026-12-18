"""CLI: python -m health <command>."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from health.collector import collect_once, shutdown_clean
from health.config import HealthConfig


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="health", description="FluorCam gateway health tools")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("sample", help="Run one sample cycle and append JSONL")
    sub.add_parser("collect-once", help="Alias for sample")
    sub.add_parser("shutdown-clean", help="Mark clean shutdown and append stop event")

    plot = sub.add_parser("plot", help="Plot JSONL to PNG")
    plot.add_argument("--input", type=Path, default=None)
    plot.add_argument("--output", type=Path, default=None)

    sync = sub.add_parser("sync", help="Prepare git publish bundle under data/campaigns/health-logging/runs/")
    sync.add_argument("--prepare", action="store_true", default=True, help="Prepare bundle (default)")
    sync.add_argument("--out-root", type=Path, default=None, help="Override runs/ directory")
    sync.add_argument("--skip-plot", action="store_true")
    sync.add_argument(
        "--since-last",
        action="store_true",
        help="Only records newer than the newest published run; write nothing if none",
    )

    dash = sub.add_parser("dashboard", help="Write stretch static HTML dashboard")
    dash.add_argument("--output", type=Path, default=None)

    val = sub.add_parser(
        "validate",
        help="Validate each sensor on the gateway before deploying the collector (no JSONL write)",
    )
    val.add_argument(
        "--require-camera",
        action="store_true",
        help="Fail if Player One USB camera is not present",
    )

    return p


def main(argv: Optional[List[str]] = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    args = build_parser().parse_args(argv)
    cfg = HealthConfig.from_env()

    if args.cmd in ("sample", "collect-once"):
        n = collect_once(cfg)
        print(f"wrote {n} records to {cfg.jsonl_path}")
        return 0

    if args.cmd == "shutdown-clean":
        shutdown_clean(cfg)
        print(f"marked clean shutdown; appended stop event to {cfg.jsonl_path}")
        return 0

    if args.cmd == "plot":
        from health.plot import plot_jsonl

        inp = args.input or cfg.jsonl_path
        out = args.output or (cfg.data_dir / "plot.png")
        path = plot_jsonl(inp, out)
        print(path)
        return 0

    if args.cmd == "sync":
        from health.sync import prepare_bundle

        dest = prepare_bundle(
            cfg, out_root=args.out_root, skip_plot=args.skip_plot, since_last=args.since_last
        )
        if dest is None:
            print("no new records since last published run; nothing to publish")
            return 0
        print(dest)
        print("Commit and push this directory (see PUBLISH.md). Do not use Teams/OneDrive for data.")
        return 0

    if args.cmd == "dashboard":
        from health.dashboard import write_dashboard

        path = write_dashboard(cfg, output=args.output)
        print(path)
        return 0

    if args.cmd == "validate":
        from health.validate import format_report, run_validation, validate_exit_code

        results = run_validation(cfg, require_camera=args.require_camera)
        print(format_report(results), end="")
        return validate_exit_code(results)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
