"""JSONL record helpers for health samples and events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, MutableMapping, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sample(
    source: str,
    metric: str,
    value: float,
    unit: str,
    *,
    ts: Optional[str] = None,
    tags: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "kind": "sample",
        "ts": ts or utc_now_iso(),
        "source": source,
        "metric": metric,
        "value": value,
        "unit": unit,
    }
    if tags:
        rec["tags"] = dict(tags)
    return rec


def event(
    source: str,
    event_kind: str,
    *,
    severity: str = "info",
    detail: Optional[Mapping[str, Any]] = None,
    ts: Optional[str] = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "kind": "event",
        "ts": ts or utc_now_iso(),
        "source": source,
        "event_kind": event_kind,
        "severity": severity,
    }
    if detail:
        rec["detail"] = dict(detail)
    return rec


def validate_record(rec: Mapping[str, Any]) -> None:
    if "kind" not in rec or "ts" not in rec or "source" not in rec:
        raise ValueError(f"record missing required fields: {rec!r}")
    if rec["kind"] == "sample":
        for key in ("metric", "value", "unit"):
            if key not in rec:
                raise ValueError(f"sample missing {key}: {rec!r}")
    elif rec["kind"] == "event":
        if "event_kind" not in rec:
            raise ValueError(f"event missing event_kind: {rec!r}")
    else:
        raise ValueError(f"unknown kind: {rec.get('kind')!r}")


def merge_tags(base: Optional[MutableMapping[str, Any]], extra: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(base or {})
    out.update(extra)
    return out
