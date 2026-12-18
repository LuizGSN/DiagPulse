"""Privacy/LGPD sanitization helpers for diagnostic reports."""

from __future__ import annotations

import hashlib
import ipaddress
import re
from typing import Any

from jareiniciou.models import CheckResult, HostInfo

IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
USER_PATH_RE = re.compile(r"([A-Za-z]:\\Users\\)([^\\\s]+)", re.IGNORECASE)


def pseudonymize_hostname(hostname: str) -> str:
    """Return a deterministic anonymized host identifier preserving correlation."""
    digest = hashlib.sha256(hostname.encode("utf-8")).hexdigest()[:8].upper()
    return f"WS-{digest}"


def mask_ip(ip_str: str) -> str:
    """Mask private or internal IPv4 addresses while keeping network class readable."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return ip_str

    if isinstance(ip_obj, ipaddress.IPv4Address):
        if ip_obj.is_loopback:
            return ip_str
        octets = ip_str.split(".")
        if ip_obj.is_private:
            return f"{octets[0]}.{octets[1]}.x.x"
        return f"{octets[0]}.x.x.{octets[3]}"
    return "ipv6-redacted"


def sanitize_text(text: str) -> str:
    """Mask IPv4 addresses and Windows user profile folder names inside text."""
    masked = IPV4_RE.sub(lambda m: mask_ip(m.group(0)), text)
    masked = USER_PATH_RE.sub(r"\1<USER>", masked)
    return masked


def sanitize_value(value: Any) -> Any:
    """Recursively sanitize dicts, lists, and strings."""
    if isinstance(value, str):
        return sanitize_text(value)
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    if isinstance(value, dict):
        sanitized_dict: dict[str, Any] = {}
        for key, val in value.items():
            lower_key = str(key).lower()
            if lower_key in {"username", "user", "logged_user", "mac_address", "mac"}:
                sanitized_dict[key] = "<REDACTED>"
            elif "ip" in lower_key and isinstance(val, str):
                sanitized_dict[key] = mask_ip(val)
            else:
                sanitized_dict[key] = sanitize_value(val)
        return sanitized_dict
    return value


def sanitize_report_data(host: HostInfo, checks: list[CheckResult]) -> tuple[HostInfo, list[CheckResult]]:
    """Return sanitized copies of host metadata and check results."""
    machine_id = host.machine_id
    if not machine_id.startswith("MID-"):
        digest = hashlib.sha256(machine_id.encode("utf-8")).hexdigest()[:16].upper()
        machine_id = f"MID-{digest}"

    sanitized_host = HostInfo(
        hostname=pseudonymize_hostname(host.hostname),
        os_name=host.os_name,
        os_version=host.os_version,
        architecture=host.architecture,
        uptime_seconds=host.uptime_seconds,
        machine_id=machine_id,
    )

    sanitized_checks: list[CheckResult] = []
    for check in checks:
        sanitized_checks.append(
            CheckResult(
                category=check.category,
                name=check.name,
                status=check.status,
                message=sanitize_text(check.message),
                metric_value=sanitize_value(check.metric_value),
                metric_unit=check.metric_unit,
                details=sanitize_value(check.details),
                duration_ms=check.duration_ms,
                critical=check.critical,
            )
        )

    return sanitized_host, sanitized_checks
