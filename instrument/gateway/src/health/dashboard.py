"""Stretch: static HTML dashboard from JSONL (local file; not team Connect substitute)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, List, Mapping, Optional

from health.config import HealthConfig
from health.jsonl import read_records
from health.plot import series_from_records


def render_html(records: List[Mapping[str, Any]], *, title: str = "FluorCam health") -> str:
    series, events = series_from_records(list(records))
    samples = [r for r in records if r.get("kind") == "sample"]
    evs = [r for r in records if r.get("kind") == "event"]

    rows = []
    for key in sorted(series.keys()):
        pts = series[key]
        if not pts:
            continue
        last_ts, last_val = pts[-1]
        rows.append(
            "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                html.escape(key),
                html.escape(str(last_val)),
                len(pts),
                html.escape(last_ts.isoformat()),
            )
        )

    event_rows = []
    for ts, src, kind in events[-50:]:
        event_rows.append(
            "<tr><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                html.escape(ts.isoformat()),
                html.escape(src),
                html.escape(kind),
            )
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 1.5rem; background: #f6f7f9; color: #1a1a1a; }}
    h1 {{ font-size: 1.4rem; }}
    .meta {{ color: #444; margin-bottom: 1rem; }}
    table {{ border-collapse: collapse; width: 100%; background: #fff; margin-bottom: 1.5rem; }}
    th, td {{ border: 1px solid #ddd; padding: 0.4rem 0.6rem; text-align: left; font-size: 0.9rem; }}
    th {{ background: #eef1f5; }}
    .note {{ font-size: 0.85rem; color: #555; max-width: 40rem; }}
  </style>
</head>
<body>
  <h1>{html.escape(title)}</h1>
  <p class="meta">{len(samples)} samples · {len(evs)} events · {len(records)} records</p>
  <p class="note">Stretch dashboard for local/gateway viewing. Team campaign review uses git
  <code>data/campaigns/health-logging/runs/</code> after <code>git pull</code> — not Teams/OneDrive,
  and not a substitute for Connect-limited remote shell.</p>
  <h2>Latest metrics</h2>
  <table>
    <thead><tr><th>series</th><th>last</th><th>n</th><th>last ts</th></tr></thead>
    <tbody>
      {''.join(rows) if rows else '<tr><td colspan="4">(no samples)</td></tr>'}
    </tbody>
  </table>
  <h2>Recent events</h2>
  <table>
    <thead><tr><th>ts</th><th>source</th><th>kind</th></tr></thead>
    <tbody>
      {''.join(event_rows) if event_rows else '<tr><td colspan="3">(no events)</td></tr>'}
    </tbody>
  </table>
  <script type="application/json" id="raw-tail">{html.escape(json.dumps(records[-20:], default=str))}</script>
</body>
</html>
"""


def write_dashboard(
    cfg: Optional[HealthConfig] = None,
    *,
    output: Optional[Path] = None,
) -> Path:
    cfg = cfg or HealthConfig.from_env()
    out = Path(output) if output else (cfg.data_dir / "dashboard.html")
    records = read_records(cfg.jsonl_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(records), encoding="utf-8")
    return out
