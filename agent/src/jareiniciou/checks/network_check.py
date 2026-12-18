"""Network interfaces, gateway, DNS resolution, ICMP ping, and TCP port checks."""

from __future__ import annotations

import json
import platform
import re
import socket
import time

import psutil

from jareiniciou.checks.base import run_check_safely, run_subprocess_safe
from jareiniciou.config import AgentConfig, TcpTarget
from jareiniciou.models import CheckResult

PING_TIME_RE = re.compile(r"(?:time|tempo)[=<]\s*(\d+(?:\.\d+)?)\s*ms", re.IGNORECASE)


def _check_interfaces_and_gateway() -> CheckResult:
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()

    active_nics: list[dict[str, str]] = []
    for nic_name, nic_addrs in addrs.items():
        nic_stat = stats.get(nic_name)
        if not nic_stat or not nic_stat.isup:
            continue
        if "loopback" in nic_name.lower():
            continue
        for addr in nic_addrs:
            if addr.family == socket.AF_INET and not addr.address.startswith("127."):
                active_nics.append({"interface": nic_name, "ipv4": addr.address})

    gateways: list[str] = []
    dns_servers: list[str] = []

    if platform.system() == "Windows":
        ps_cmd = (
            "$gw = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
            "Select-Object -ExpandProperty NextHop); "
            "$dns = @(Get-DnsClientServerAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
            "Select-Object -ExpandProperty ServerAddresses); "
            "@{ Gateways = $gw; Dns = $dns } | ConvertTo-Json -Compress"
        )
        proc = run_subprocess_safe(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
            timeout_sec=12.0,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            try:
                parsed = json.loads(proc.stdout.strip())
                if isinstance(parsed, dict):
                    gw_raw = parsed.get("Gateways") or []
                    if isinstance(gw_raw, str):
                        gateways.append(gw_raw)
                    elif isinstance(gw_raw, list):
                        gateways.extend(str(g) for g in gw_raw if g and g != "0.0.0.0")

                    dns_raw = parsed.get("Dns") or []
                    if isinstance(dns_raw, str):
                        dns_servers.append(dns_raw)
                    elif isinstance(dns_raw, list):
                        dns_servers.extend(str(d) for d in dns_raw if d)
            except json.JSONDecodeError:
                pass

    if not active_nics:
        return CheckResult(
            category="network",
            name="network_interfaces",
            status="fail",
            metric_value=0,
            metric_unit="interfaces",
            message="No active non-loopback IPv4 network interfaces detected",
            critical=True,
        )

    if platform.system() == "Windows" and not gateways:
        return CheckResult(
            category="network",
            name="network_interfaces",
            status="warn",
            metric_value=len(active_nics),
            metric_unit="interfaces",
            message=f"{len(active_nics)} active interface(s), but no IPv4 default gateway found",
            details={"interfaces": active_nics, "dns_servers": dns_servers[:6]},
        )

    return CheckResult(
        category="network",
        name="network_interfaces",
        status="pass",
        metric_value=len(active_nics),
        metric_unit="interfaces",
        message=f"{len(active_nics)} active interface(s); gateway detected",
        details={
            "interfaces": active_nics,
            "gateways": list(dict.fromkeys(gateways)),
            "dns_servers": list(dict.fromkeys(dns_servers))[:6],
        },
    )


def _check_dns_targets(config: AgentConfig) -> CheckResult:
    if not config.dns_targets:
        return CheckResult(
            category="network",
            name="dns_resolution",
            status="skip",
            message="No DNS targets configured",
        )

    resolved: list[dict[str, object]] = []
    failed_hosts: list[str] = []

    for target in config.dns_targets:
        start = time.perf_counter()
        try:
            infos = socket.getaddrinfo(target, None, family=socket.AF_INET)
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            ip_addr = infos[0][4][0] if infos else None
            resolved.append({"host": target, "ip": ip_addr, "latency_ms": latency_ms})
        except OSError:
            failed_hosts.append(target)

    if len(failed_hosts) == len(config.dns_targets):
        return CheckResult(
            category="network",
            name="dns_resolution",
            status="fail",
            metric_value=0,
            metric_unit="resolved",
            message=f"All DNS resolution targets failed: {', '.join(failed_hosts)}",
            details={"resolved": resolved, "failed": failed_hosts},
            critical=True,
        )

    if failed_hosts:
        return CheckResult(
            category="network",
            name="dns_resolution",
            status="warn",
            metric_value=len(resolved),
            metric_unit="resolved",
            message=f"Partial DNS failure ({len(failed_hosts)} failed): {', '.join(failed_hosts)}",
            details={"resolved": resolved, "failed": failed_hosts},
        )

    avg_ms = round(sum(float(item["latency_ms"]) for item in resolved) / len(resolved), 1)
    return CheckResult(
        category="network",
        name="dns_resolution",
        status="pass",
        metric_value=avg_ms,
        metric_unit="ms",
        message=f"All {len(resolved)} DNS target(s) resolved (avg {avg_ms} ms)",
        details={"resolved": resolved},
    )


def _check_ping_targets(config: AgentConfig) -> CheckResult:
    if not config.ping_targets:
        return CheckResult(
            category="network",
            name="icmp_ping",
            status="skip",
            message="No ping targets configured",
        )

    is_windows = platform.system() == "Windows"
    results: list[dict[str, object]] = []
    failures = 0

    for host in config.ping_targets:
        cmd = ["ping", "-n", "1", "-w", "1500", host] if is_windows else ["ping", "-c", "1", "-W", "2", host]
        proc = run_subprocess_safe(cmd, timeout_sec=4.0)
        if proc.returncode == 0:
            match = PING_TIME_RE.search(proc.stdout)
            rtt = float(match.group(1)) if match else None
            results.append({"host": host, "reachable": True, "rtt_ms": rtt})
        else:
            failures += 1
            results.append({"host": host, "reachable": False, "rtt_ms": None})

    if failures == len(config.ping_targets):
        return CheckResult(
            category="network",
            name="icmp_ping",
            status="warn",
            metric_value=0,
            metric_unit="reachable",
            message=f"All {failures} ICMP ping target(s) unreachable (ICMP may be filtered)",
            details={"targets": results},
        )
    if failures > 0:
        return CheckResult(
            category="network",
            name="icmp_ping",
            status="warn",
            metric_value=len(results) - failures,
            metric_unit="reachable",
            message=f"{failures} of {len(results)} ICMP ping target(s) unreachable",
            details={"targets": results},
        )

    rtts = [float(item["rtt_ms"]) for item in results if item["rtt_ms"] is not None]
    avg_rtt = round(sum(rtts) / len(rtts), 1) if rtts else None
    return CheckResult(
        category="network",
        name="icmp_ping",
        status="pass",
        metric_value=avg_rtt,
        metric_unit="ms",
        message=f"All {len(results)} ping target(s) reachable",
        details={"targets": results},
    )


def _check_tcp_targets(targets: tuple[TcpTarget, ...]) -> CheckResult:
    if not targets:
        return CheckResult(
            category="network",
            name="tcp_connectivity",
            status="skip",
            message="No TCP targets configured",
        )

    results: list[dict[str, object]] = []
    failed_names: list[str] = []

    for target in targets:
        start = time.perf_counter()
        try:
            with socket.create_connection((target.host, target.port), timeout=target.timeout_sec):
                latency_ms = round((time.perf_counter() - start) * 1000, 1)
                results.append(
                    {
                        "name": target.name,
                        "host": target.host,
                        "port": target.port,
                        "reachable": True,
                        "latency_ms": latency_ms,
                    }
                )
        except OSError as exc:
            failed_names.append(f"{target.name} ({target.host}:{target.port})")
            results.append(
                {
                    "name": target.name,
                    "host": target.host,
                    "port": target.port,
                    "reachable": False,
                    "error": str(exc),
                }
            )

    if len(failed_names) == len(targets):
        return CheckResult(
            category="network",
            name="tcp_connectivity",
            status="fail",
            metric_value=0,
            metric_unit="reachable",
            message=f"All TCP targets failed: {', '.join(failed_names)}",
            details={"targets": results},
        )

    if failed_names:
        return CheckResult(
            category="network",
            name="tcp_connectivity",
            status="warn",
            metric_value=len(targets) - len(failed_names),
            metric_unit="reachable",
            message=f"Unreachable TCP target(s): {', '.join(failed_names)}",
            details={"targets": results},
        )

    avg_ms = round(sum(float(item["latency_ms"]) for item in results) / len(results), 1)
    return CheckResult(
        category="network",
        name="tcp_connectivity",
        status="pass",
        metric_value=avg_ms,
        metric_unit="ms",
        message=f"All {len(targets)} TCP endpoint(s) reachable (avg {avg_ms} ms)",
        details={"targets": results},
    )


def run_network_checks(config: AgentConfig) -> list[CheckResult]:
    """Run network interface, DNS, ICMP, and TCP connectivity checks."""
    return [
        run_check_safely("network", "network_interfaces", _check_interfaces_and_gateway),
        run_check_safely("network", "dns_resolution", lambda: _check_dns_targets(config)),
        run_check_safely("network", "icmp_ping", lambda: _check_ping_targets(config)),
        run_check_safely("network", "tcp_connectivity", lambda: _check_tcp_targets(config.tcp_targets)),
    ]
