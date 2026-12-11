"""Discrete health event helpers."""

from health.events.boot import detect_boot_events
from health.events.moonraker_state import detect_moonraker_state_change

__all__ = ["detect_boot_events", "detect_moonraker_state_change"]
