"""Safe DNS cache flush and immediate network re-verification."""

from __future__ import annotations

import platform
from dataclasses import dataclass

from jareiniciou.checks.base import run_subprocess_safe
from jareiniciou.checks.network_check import _check_dns_targets, _check_tcp_targets
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult


@dataclass(slots=True)
class DnsFixResult:
    """Result of flushing DNS cache and re-testing configured targets."""

    flushed: bool
    flush_message: str
    checks: list[CheckResult]


def flush_dns_and_retest(config: AgentConfig) -> DnsFixResult:
    """Run ipconfig /flushdns on Windows and immediately re-verify DNS and TCP targets."""
    if platform.system() != "Windows":
        flushed = False
        flush_msg = "ipconfig /flushdns skipped on non-Windows host"
    else:
        proc = run_subprocess_safe(["ipconfig", "/flushdns"], timeout_sec=8.0)
        flushed = proc.returncode == 0
        if flushed:
            flush_msg = "Cache DNS limpo com sucesso (ipconfig /flushdns)."
        else:
            raw_err = (proc.stderr or proc.stdout or "").strip()
            flush_msg = raw_err.splitlines()[-1] if raw_err else "Falha ao executar ipconfig /flushdns."

    checks = [
        _check_dns_targets(config),
        _check_tcp_targets(config.tcp_targets),
    ]
    return DnsFixResult(flushed=flushed, flush_message=flush_msg, checks=checks)
