"""Constants for the PowerView Connect integration."""

from typing import Final

DOMAIN: Final = "powerview_connect"
MANUFACTURER: Final = "Hunter Douglas"

CONF_MOTION_POLL_INTERVAL: Final = "motion_poll_interval"
CONF_REFRESH_MINUTES: Final = "refresh_minutes"
CONF_IGNORE_WIRED_BATTERY_WARNING: Final = "ignore_wired_battery_warning"
"""Whether the low battery a gateway can report for a hard-wired shade, which has none, is ignored."""
DEFAULT_MOTION_POLL_INTERVAL: Final = 1.0
"""Seconds between two reads of a moving shade: it reports a new position about once a second."""
DEFAULT_REFRESH_MINUTES: Final = 10
"""Minutes between two reads of the whole home, in case an event was missed."""

EVENT_SHADE_STALLED: Final = f"{DOMAIN}_shade_stalled"

SERVICE_SET_POSITIONS: Final = "set_positions"
ATTR_TOP: Final = "top"
ATTR_BOTTOM: Final = "bottom"
