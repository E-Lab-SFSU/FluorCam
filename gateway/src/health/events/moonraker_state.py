"""Detect Moonraker/Klipper state transitions from sample tags / prior state."""

from __future__ import annotations

from typing import Any, List, Mapping, MutableMapping, Optional, Tuple

from health.schema import event


def extract_klipper_state(records: List[Mapping[str, Any]]) -> Optional[str]:
    for rec in records:
        if rec.get("kind") != "sample":
            continue
        if rec.get("source") == "moonraker" and rec.get("metric") == "klipper_state_code":
            tags = rec.get("tags") or {}
            state = tags.get("state")
            if isinstance(state, str):
                return state
    return None


def detect_moonraker_state_change(
    records: List[Mapping[str, Any]],
    state: MutableMapping[str, Any],
) -> Tuple[List[dict[str, Any]], dict[str, Any]]:
    current = extract_klipper_state(list(records))
    out: List[dict[str, Any]] = []
    new_state = dict(state)
    if current is None:
        # unreachable already emitted by probe
        prev = new_state.get("klipper_state")
        if prev is not None and new_state.get("moonraker_reachable") is not False:
            # If this cycle had unreachable event, mark down
            if any(
                r.get("kind") == "event" and r.get("event_kind") == "unreachable" and r.get("source") == "moonraker"
                for r in records
            ):
                out.append(
                    event(
                        "moonraker",
                        "klipper_state_change",
                        severity="warning",
                        detail={"from": prev, "to": None},
                    )
                )
                new_state["klipper_state"] = None
                new_state["moonraker_reachable"] = False
        return out, new_state

    prev = new_state.get("klipper_state")
    new_state["moonraker_reachable"] = True
    if prev != current:
        out.append(
            event(
                "moonraker",
                "klipper_state_change",
                severity="info",
                detail={"from": prev, "to": current},
            )
        )
        new_state["klipper_state"] = current
    return out, new_state
