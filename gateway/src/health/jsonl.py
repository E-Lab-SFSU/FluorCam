"""Append and read health JSONL files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping

from health.paths import default_jsonl_path, default_live_dir
from health.schema import validate_record

__all__ = [
    "append_record",
    "append_records",
    "default_data_dir",
    "default_jsonl_path",
    "iter_records",
    "read_records",
]


def default_data_dir() -> Path:
    return default_live_dir()


def append_records(path: Path, records: Iterable[Mapping[str, Any]]) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("a", encoding="utf-8") as fh:
        for rec in records:
            validate_record(rec)
            fh.write(json.dumps(rec, separators=(",", ":"), sort_keys=True))
            fh.write("\n")
            count += 1
    return count


def append_record(path: Path, record: Mapping[str, Any]) -> None:
    append_records(path, [record])


def iter_records(path: Path) -> Iterator[dict[str, Any]]:
    path = Path(path)
    if not path.is_file():
        return
        yield  # pragma: no cover
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def read_records(path: Path) -> list[dict[str, Any]]:
    return list(iter_records(path))
