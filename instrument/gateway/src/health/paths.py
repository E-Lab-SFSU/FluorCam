"""Repo and live-spool path helpers."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

CAMPAIGN_ID = "health-logging"
LIVE_REL = Path("fluorcam-data") / "live" / CAMPAIGN_ID
PUBLISH_REL = Path("data") / "campaigns" / CAMPAIGN_ID / "runs"


def default_live_dir() -> Path:
    return Path.home() / LIVE_REL


def default_jsonl_path() -> Path:
    return default_live_dir() / "health.jsonl"


def find_repo_root(start: Optional[Path] = None) -> Optional[Path]:
    env = os.environ.get("FLUORCAM_REPO_ROOT")
    if env:
        p = Path(env).expanduser().resolve()
        if (p / "data" / "campaigns" / CAMPAIGN_ID).is_dir() or (p / ".git").exists():
            return p

    here = (start or Path.cwd()).resolve()
    for candidate in [here, *here.parents]:
        marker = candidate / "data" / "campaigns" / CAMPAIGN_ID
        if marker.is_dir():
            return candidate
        if (candidate / ".git").exists() and (candidate / "instrument" / "gateway").is_dir():
            return candidate
    # Package lives at instrument/gateway/src/health → repo is parents[4]
    pkg = Path(__file__).resolve()
    maybe = pkg.parents[4]
    if (maybe / "data" / "campaigns" / CAMPAIGN_ID).is_dir():
        return maybe
    # Fallback if layout older / unexpected
    maybe3 = pkg.parents[3]
    if (maybe3 / "data" / "campaigns" / CAMPAIGN_ID).is_dir():
        return maybe3
    return None


def default_publish_runs_root() -> Path:
    root = find_repo_root()
    if root is not None:
        return root / PUBLISH_REL
    return Path.cwd() / PUBLISH_REL
