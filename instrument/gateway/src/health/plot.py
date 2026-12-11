"""Plot health JSONL to PNG (optional matplotlib)."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple


def _parse_ts(ts: str) -> datetime:
    # Support +00:00 and Z
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    return datetime.fromisoformat(ts)


def series_from_records(
    records: List[Mapping[str, Any]],
) -> Tuple[Dict[str, List[Tuple[datetime, float]]], List[Tuple[datetime, str, str]]]:
    series: Dict[str, List[Tuple[datetime, float]]] = defaultdict(list)
    events: List[Tuple[datetime, str, str]] = []
    for rec in records:
        try:
            ts = _parse_ts(str(rec["ts"]))
        except (KeyError, ValueError):
            continue
        if rec.get("kind") == "sample":
            key = f"{rec.get('source')}.{rec.get('metric')}"
            try:
                series[key].append((ts, float(rec["value"])))
            except (KeyError, TypeError, ValueError):
                continue
        elif rec.get("kind") == "event":
            events.append((ts, str(rec.get("source")), str(rec.get("event_kind"))))
    return series, events


def plot_jsonl(
    input_path: Path,
    output_path: Path,
    *,
    title: str = "FluorCam health",
) -> Path:
    from health.jsonl import read_records

    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit(
            "matplotlib is required for plot; pip install 'fluorcam-health[plot]' or matplotlib"
        ) from exc

    records = read_records(input_path)
    series, events = series_from_records(records)

    # Prefer temperature-like metrics for main panels
    temp_keys = sorted(k for k in series if k.endswith("_temp_c") or k.endswith("temp_c"))
    other_keys = sorted(k for k in series if k not in temp_keys and not k.endswith("state_code"))

    n_panels = 1 + (1 if other_keys else 0) + (1 if events else 0)
    fig, axes = plt.subplots(n_panels, 1, figsize=(11, 3.2 * n_panels), sharex=True)
    if n_panels == 1:
        axes = [axes]

    ax_i = 0
    ax = axes[ax_i]
    if temp_keys:
        for key in temp_keys:
            xs, ys = zip(*series[key])
            ax.plot(xs, ys, label=key)
        ax.set_ylabel("°C")
        ax.legend(loc="best", fontsize=8)
    else:
        ax.text(0.5, 0.5, "no temperature samples", ha="center", va="center", transform=ax.transAxes)
    ax.set_title(title)
    ax_i += 1

    if other_keys:
        ax = axes[ax_i]
        for key in other_keys[:8]:
            xs, ys = zip(*series[key])
            ax.plot(xs, ys, label=key)
        ax.legend(loc="best", fontsize=8)
        ax.set_ylabel("value")
        ax_i += 1

    if events:
        ax = axes[ax_i]
        labels = sorted({f"{s}:{k}" for _, s, k in events})
        y_map = {lab: i for i, lab in enumerate(labels)}
        for ts, src, kind in events:
            lab = f"{src}:{kind}"
            ax.scatter(ts, y_map[lab], marker="|", s=120)
        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels, fontsize=8)
        ax.set_ylabel("events")

    axes[-1].set_xlabel("time (UTC)")
    fig.autofmt_xdate()
    fig.tight_layout()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=120)
    plt.close(fig)
    return output_path


def write_summary(records: List[Mapping[str, Any]], path: Path) -> Path:
    samples = [r for r in records if r.get("kind") == "sample"]
    events = [r for r in records if r.get("kind") == "event"]
    sources = sorted({str(r.get("source")) for r in records})
    lines = [
        "# FluorCam health run summary",
        "",
        f"- Records: {len(records)} ({len(samples)} samples, {len(events)} events)",
        f"- Sources: {', '.join(sources) if sources else '(none)'}",
    ]
    if records:
        lines.append(f"- First ts: {records[0].get('ts')}")
        lines.append(f"- Last ts: {records[-1].get('ts')}")
    event_kinds = sorted({str(r.get('event_kind')) for r in events})
    if event_kinds:
        lines.append(f"- Event kinds: {', '.join(event_kinds)}")
    lines.append("")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
