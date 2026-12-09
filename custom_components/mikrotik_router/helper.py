"""Helper functions for Mikrotik Router."""

from __future__ import annotations

import ipaddress
import re

from .const import DEFAULT_PORT

INVALID_ROUTER_IDENTIFIERS = {"", "n/a", "none", "unknown"}


# ---------------------------
#   format_attribute
# ---------------------------
def format_attribute(attr):
    res = attr.replace("-", "_")
    res = res.replace(" ", "_")
    res = res.lower()
    return res


# ---------------------------
#   format_value
# ---------------------------
def format_value(res):
    res = res.replace("dhcp", "DHCP")
    res = res.replace("dns", "DNS")
    res = res.replace("capsman", "CAPsMAN")
    res = res.replace("wireless", "Wireless")
    res = res.replace("restored", "Restored")
    return res


# ---------------------------
#   parse_routeros_duration_ms
# ---------------------------
_DURATION_UNITS_MS = {
    "w": 604_800_000.0,
    "d": 86_400_000.0,
    "h": 3_600_000.0,
    "m": 60_000.0,
    "s": 1_000.0,
    "ms": 1.0,
    "us": 0.001,
    "ns": 0.000001,
}
_DURATION_PART = re.compile(r"(\d+(?:\.\d+)?)(ms|us|ns|w|d|h|m|s)")
_DURATION_FULL = re.compile(r"(?:\d+(?:\.\d+)?(?:ms|us|ns|w|d|h|m|s))+")
_DURATION_CLOCK = re.compile(r"(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)")


def parse_routeros_duration_ms(value) -> float | None:
    """Convert a RouterOS duration (e.g. '1ms288us', '1s5ms', '00:00:01.5') to milliseconds."""
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        return round(float(value), 3)

    value = str(value).strip()
    if not value:
        return None

    if _DURATION_FULL.fullmatch(value):
        total = sum(
            float(number) * _DURATION_UNITS_MS[unit]
            for number, unit in _DURATION_PART.findall(value)
        )
        return round(total, 3)

    if match := _DURATION_CLOCK.fullmatch(value):
        hours, minutes, seconds = match.groups()
        total = (int(hours or 0) * 3600 + int(minutes) * 60 + float(seconds)) * 1000
        return round(total, 3)

    return None


# ---------------------------
#   normalize_routeros_version
# ---------------------------
def normalize_routeros_version(version: str) -> str:
    """Strip channel suffixes like '7.23 (stable)' for version comparisons."""
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", str(version))
    if not match:
        raise ValueError(f"Version format is not recognized: {version}")
    return match.group(1)


# ---------------------------
#   parse_routeros_major_minor
# ---------------------------
def parse_routeros_major_minor(version: str) -> tuple[int, int]:
    """Return major/minor integers from a RouterOS version string."""
    parts = normalize_routeros_version(version).split(".")
    return int(parts[0]), int(parts[1])


# ---------------------------
#   normalize_router_host
# ---------------------------
def normalize_router_host(host: str) -> str:
    """Normalize a router host for fallback identity matching."""
    normalized_host = host.strip().strip("[]")
    try:
        return ipaddress.ip_address(normalized_host).compressed
    except ValueError:
        return normalized_host.rstrip(".").casefold()


# ---------------------------
#   router_unique_id
# ---------------------------
def router_unique_id(
    host: str,
    port: int = DEFAULT_PORT,
    use_ssl: bool = False,
    serial_number=None,
    software_id=None,
    system_id=None,
) -> str:
    """Return the best available unique ID for a router."""
    for prefix, identifier in (
        ("routerboard", serial_number),
        ("routeros-system-id", system_id),
        ("routeros-software-id", software_id),
    ):
        if identifier is None:
            continue

        normalized_identifier = str(identifier).strip().casefold()
        if normalized_identifier not in INVALID_ROUTER_IDENTIFIERS:
            return f"{prefix}:{normalized_identifier}"

    effective_port = port or (8729 if use_ssl else 8728)
    return f"endpoint:{normalize_router_host(host)}|{effective_port}"
