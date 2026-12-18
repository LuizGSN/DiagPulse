"""System hardware, OS uptime, memory, and disk space checks."""

from __future__ import annotations

import hashlib
import platform
import socket
import time
import uuid

import psutil

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult, HostInfo

INVALID_SMBIOS_UUIDS = {
    "",
    "00000000-0000-0000-0000-000000000000",
    "FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF",
}


def _read_windows_machine_guid() -> str:
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0),
        ) as key:
            val, _ = winreg.QueryValueEx(key, "MachineGuid")
            return str(val).strip()
    except Exception:  # noqa: BLE001
        return ""


def _read_windows_smbios_uuid() -> str:
    proc = run_subprocess_safe(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "(Get-CimInstance -ClassName Win32_ComputerSystemProduct -ErrorAction SilentlyContinue).UUID",
        ],
        timeout_sec=4.0,
    )
    if proc.returncode != 0:
        return ""
    val = proc.stdout.strip().upper()
    return "" if val in INVALID_SMBIOS_UUIDS else val


def get_machine_id() -> str:
    """Return a deterministic hardware-backed identifier unique per physical machine."""
    parts: list[str] = []
    if platform.system() == "Windows":
        smbios = _read_windows_smbios_uuid()
        if smbios:
            parts.append(f"SMBIOS:{smbios}")
        guid = _read_windows_machine_guid()
        if guid:
            parts.append(f"GUID:{guid}")

    if not parts:
        parts.append(f"NODE:{uuid.getnode()}:{platform.machine()}")

    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16].upper()
    return f"MID-{digest}"


def collect_host_info() -> HostInfo:
    """Gather basic read-only metadata about the local host."""
    uptime_seconds = max(0, int(time.time() - psutil.boot_time()))
    return HostInfo(
        hostname=socket.gethostname(),
        os_name=platform.system(),
        os_version=platform.version(),
        architecture=platform.machine(),
        uptime_seconds=uptime_seconds,
        machine_id=get_machine_id(),
    )


def _check_uptime(uptime_seconds: int) -> CheckResult:
    days = round(uptime_seconds / 86400, 1)
    if uptime_seconds > 30 * 86400:
        return CheckResult(
            category="system",
            name="system_uptime",
            status="warn",
            metric_value=days,
            metric_unit="days",
            message=f"Station uptime is high ({days} days); reboot recommended",
            details={"uptime_seconds": uptime_seconds},
        )
    return CheckResult(
        category="system",
        name="system_uptime",
        status="pass",
        metric_value=days,
        metric_unit="days",
        message=f"Station uptime is {days} days",
        details={"uptime_seconds": uptime_seconds},
    )


def _check_cpu(config: AgentConfig) -> CheckResult:
    usage = float(psutil.cpu_percent(interval=0.4))
    cores = psutil.cpu_count(logical=True) or 1
    status = "warn" if usage >= config.cpu_warn_used_percent else "pass"
    msg = (
        f"High CPU load: {usage:.1f}% across {cores} logical cores"
        if status == "warn"
        else f"CPU load normal: {usage:.1f}% across {cores} logical cores"
    )
    return CheckResult(
        category="system",
        name="cpu_usage",
        status=status,
        metric_value=round(usage, 1),
        metric_unit="%",
        message=msg,
        details={"logical_cores": cores},
    )


def _check_memory(config: AgentConfig) -> CheckResult:
    mem = psutil.virtual_memory()
    used_pct = round(float(mem.percent), 1)
    total_gb = round(mem.total / (1024**3), 2)
    avail_gb = round(mem.available / (1024**3), 2)

    if used_pct >= config.memory_critical_used_percent:
        status = "fail"
        msg = f"Critical RAM usage: {used_pct}% ({avail_gb} GB free of {total_gb} GB)"
    elif used_pct >= config.memory_warn_used_percent:
        status = "warn"
        msg = f"High RAM usage: {used_pct}% ({avail_gb} GB free of {total_gb} GB)"
    else:
        status = "pass"
        msg = f"RAM usage normal: {used_pct}% ({avail_gb} GB free of {total_gb} GB)"

    return CheckResult(
        category="system",
        name="memory_usage",
        status=status,
        metric_value=used_pct,
        metric_unit="%",
        message=msg,
        details={"total_gb": total_gb, "available_gb": avail_gb},
    )


def _check_disks(config: AgentConfig) -> CheckResult:
    drives: list[dict[str, object]] = []
    min_free_pct: float | None = None

    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts.lower() or not part.fstype:
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except PermissionError:
            continue

        free_pct = round((usage.free / usage.total) * 100, 1) if usage.total > 0 else 0.0
        drives.append(
            {
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": round(usage.total / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
                "free_percent": free_pct,
            }
        )
        if min_free_pct is None or free_pct < min_free_pct:
            min_free_pct = free_pct

    if min_free_pct is None:
        return CheckResult(
            category="system",
            name="disk_space_min",
            status="skip",
            message="No accessible fixed disks found",
        )

    if min_free_pct <= config.disk_critical_free_percent:
        status = "fail"
        msg = f"Critical disk space: lowest volume has {min_free_pct}% free"
        critical = True
    elif min_free_pct <= config.disk_warn_free_percent:
        status = "warn"
        msg = f"Low disk space: lowest volume has {min_free_pct}% free"
        critical = False
    else:
        status = "pass"
        msg = f"Disk space healthy: lowest volume has {min_free_pct}% free"
        critical = False

    return CheckResult(
        category="system",
        name="disk_space_min",
        status=status,
        metric_value=min_free_pct,
        metric_unit="%",
        message=msg,
        details={"drives": drives},
        critical=critical,
    )


def run_system_checks(config: AgentConfig, host_info: HostInfo) -> list[CheckResult]:
    """Run all system hardware and OS health checks."""
    return [
        run_check_safely("system", "system_uptime", lambda: _check_uptime(host_info.uptime_seconds)),
        run_check_safely("system", "cpu_usage", lambda: _check_cpu(config)),
        run_check_safely("system", "memory_usage", lambda: _check_memory(config)),
        run_check_safely("system", "disk_space_min", lambda: _check_disks(config)),
    ]
