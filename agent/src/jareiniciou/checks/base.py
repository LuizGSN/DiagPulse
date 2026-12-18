"""Shared helpers for safely executing read-only diagnostic checks."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable

from jareiniciou.models import CheckResult


def run_check_safely(
    category: str,
    name: str,
    fn: Callable[[], CheckResult],
) -> CheckResult:
    """Execute a check function, measuring duration and catching failures safely."""
    start = time.perf_counter()
    try:
        result = fn()
        result.duration_ms = int((time.perf_counter() - start) * 1000)
        return result
    except PermissionError as exc:
        return CheckResult(
            category=category,
            name=name,
            status="skip",
            message=f"Permission denied during check: {exc}",
            duration_ms=int((time.perf_counter() - start) * 1000),
        )
    except subprocess.TimeoutExpired:
        return CheckResult(
            category=category,
            name=name,
            status="warn",
            message="Check timed out before completing",
            duration_ms=int((time.perf_counter() - start) * 1000),
        )
    except Exception as exc:  # noqa: BLE001
        return CheckResult(
            category=category,
            name=name,
            status="warn",
            message=f"Unexpected error: {exc}",
            duration_ms=int((time.perf_counter() - start) * 1000),
        )


def run_subprocess_safe(args: list[str], timeout_sec: float = 8.0) -> subprocess.CompletedProcess[str]:
    """Run an external command without shell=True and with a strict timeout."""
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_sec,
        shell=False,
        check=False,
    )
