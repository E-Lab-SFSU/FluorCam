"""Prepare published run bundle under data/campaigns/health-logging/runs/."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional

from health.config import HealthConfig
from health.jsonl import read_records
from health.paths import CAMPAIGN_ID, default_publish_runs_root
from health.plot import plot_jsonl, write_summary


def run_stamp(now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%d-%H%M")


def _file_entry(path: Path, role: str) -> dict[str, Any]:
    return {
        "path": path.name,
        "role": role,
        "bytes": path.stat().st_size if path.is_file() else 0,
    }


def last_published_ts(runs_root: Path) -> Optional[str]:
    """Return the last record ts of the newest run under runs_root (stamps sort by time).

    Returns None when there is no run or the newest holds no records.
    """
    if not runs_root.is_dir():
        return None
    stamps = sorted(
        (p for p in runs_root.iterdir() if p.is_dir() and (p / "health.jsonl").is_file()),
        key=lambda p: p.name,
    )
    if not stamps:
        return None
    last: Optional[str] = None
    with (stamps[-1] / "health.jsonl").open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                last = json.loads(line).get("ts", last)
    return last


def _copy_since(src: Path, dest: Path, since_ts: Optional[str]) -> int:
    """Copy JSONL lines whose ts is after since_ts (all lines if None). Returns lines kept."""
    since = datetime.fromisoformat(since_ts) if since_ts else None
    kept = 0
    with src.open("r", encoding="utf-8") as fin, dest.open("w", encoding="utf-8") as fout:
        for line in fin:
            if not line.strip():
                continue
            if since is not None and datetime.fromisoformat(json.loads(line)["ts"]) <= since:
                continue
            fout.write(line if line.endswith("\n") else line + "\n")
            kept += 1
    return kept


def write_manifest(
    dest: Path, *, run_id: str, files: List[dict[str, Any]], since_ts: Optional[str] = None
) -> Path:
    manifest: dict[str, Any] = {
        "campaign": CAMPAIGN_ID,
        "run_id": run_id,
        "schema": "fluorcam.data.run.v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "files": files,
        "git_policy": "small_text_and_metadata",
    }
    if since_ts is not None:
        # Incremental run: records strictly after the previous published run's last ts.
        manifest["since_ts"] = since_ts
    path = dest / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def prepare_bundle(
    cfg: Optional[HealthConfig] = None,
    *,
    out_root: Optional[Path] = None,
    skip_plot: bool = False,
    since_last: bool = False,
) -> Optional[Path]:
    """Copy JSONL, write SUMMARY/plot/manifest under data/campaigns/health-logging/runs/<stamp>/.

    With since_last, copy only records newer than the newest published run, and return
    None (writing nothing) when there are none.
    """
    cfg = cfg or HealthConfig.from_env()
    stamp = run_stamp()
    root = Path(out_root) if out_root else default_publish_runs_root()
    dest = root / stamp

    since_ts = last_published_ts(root) if since_last else None
    if since_last:
        # A run already stamped this minute holds everything up to now: nothing new.
        if dest.exists() or not cfg.jsonl_path.is_file():
            return None
        dest.mkdir(parents=True, exist_ok=True)
        jsonl_dest = dest / "health.jsonl"
        if _copy_since(cfg.jsonl_path, jsonl_dest, since_ts) == 0:
            shutil.rmtree(dest)
            return None
    else:
        dest.mkdir(parents=True, exist_ok=True)
        jsonl_dest = dest / "health.jsonl"
        if cfg.jsonl_path.is_file():
            shutil.copy2(cfg.jsonl_path, jsonl_dest)
        else:
            jsonl_dest.write_text("", encoding="utf-8")

    records = read_records(jsonl_dest)
    write_summary(records, dest / "SUMMARY.md")

    plot_path = dest / "plot.png"
    plot_ok = False
    if not skip_plot and records:
        try:
            plot_jsonl(jsonl_dest, plot_path)
            plot_ok = plot_path.is_file()
        except SystemExit:
            (dest / "PLOT_SKIPPED.txt").write_text(
                "matplotlib not installed; SUMMARY.md and health.jsonl only\n",
                encoding="utf-8",
            )
    elif not records:
        (dest / "PLOT_SKIPPED.txt").write_text("no records to plot\n", encoding="utf-8")

    files = [
        _file_entry(jsonl_dest, "telemetry"),
        _file_entry(dest / "SUMMARY.md", "summary"),
    ]
    if plot_ok:
        files.append(_file_entry(plot_path, "plot"))
    skipped = dest / "PLOT_SKIPPED.txt"
    if skipped.is_file():
        files.append(_file_entry(skipped, "note"))

    write_manifest(dest, run_id=stamp, files=files, since_ts=since_ts if since_last else None)

    (dest / "PUBLISH.md").write_text(
        "Publish this run to GitHub (not Teams/OneDrive):\n"
        "\n"
        f"  git add data/campaigns/{CAMPAIGN_ID}/runs/{stamp}\n"
        f"  git commit -m \"data: {CAMPAIGN_ID} run {stamp}\"\n"
        "  git push\n"
        "\n"
        "Team review: git pull, then open this directory.\n",
        encoding="utf-8",
    )
    return dest
