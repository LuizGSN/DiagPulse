"""Unit tests for scoring, sanitizer, and XSS-safe HTML generation."""

from __future__ import annotations

from jareiniciou.models import CheckResult, DiagnosticReport, HostInfo
from jareiniciou.reporters.html_reporter import render_html_report
from jareiniciou.sanitizer import mask_ip, pseudonymize_hostname, sanitize_report_data
from jareiniciou.scoring import compute_summary


def test_scoring_critical_check_marks_report_critical() -> None:
    checks = [
        CheckResult(category="system", name="cpu_usage", status="pass", message="ok"),
        CheckResult(
            category="print",
            name="print_spooler_service",
            status="fail",
            message="Spooler stopped",
            critical=True,
        ),
    ]
    summary = compute_summary(checks)
    assert summary.health_score == 75
    assert summary.overall_status == "critical"
    assert summary.failed == 1


def test_scoring_warning_status_and_bounds() -> None:
    checks = [
        CheckResult(category="system", name=f"c{i}", status="fail", message="fail")
        for i in range(6)
    ]
    summary = compute_summary(checks)
    assert summary.health_score == 0
    assert summary.overall_status == "critical"

    warn_only = [CheckResult(category="network", name="icmp_ping", status="warn", message="filtered")]
    warn_summary = compute_summary(warn_only)
    assert warn_summary.health_score == 92
    assert warn_summary.overall_status == "warning"


def test_sanitizer_masks_hostname_private_ip_and_user_path() -> None:
    host = HostInfo(
        hostname="DESKTOP-REAL01",
        os_name="Windows",
        os_version="10.0.22631",
        architecture="AMD64",
        uptime_seconds=3600,
    )
    checks = [
        CheckResult(
            category="network",
            name="network_interfaces",
            status="pass",
            message=r"IP 192.168.15.44 path C:\Users\luiz.gonzaga\file.log",
            details={"ip": "10.20.30.40", "username": "luiz.gonzaga"},
        )
    ]
    s_host, s_checks = sanitize_report_data(host, checks)
    assert s_host.hostname.startswith("WS-")
    assert s_host.hostname == pseudonymize_hostname("DESKTOP-REAL01")
    assert "192.168.15.44" not in s_checks[0].message
    assert "192.168.x.x" in s_checks[0].message
    assert "luiz.gonzaga" not in s_checks[0].message
    assert s_checks[0].details["ip"] == "10.20.x.x"
    assert s_checks[0].details["username"] == "<REDACTED>"
    assert mask_ip("127.0.0.1") == "127.0.0.1"


def test_html_reporter_escapes_script_injection() -> None:
    host = HostInfo(
        hostname="<script>alert(1)</script>",
        os_name="Windows",
        os_version="11",
        architecture="AMD64",
        uptime_seconds=120,
    )
    checks = [
        CheckResult(
            category="print",
            name="printer_queues",
            status="warn",
            message='<img src=x onerror="alert(2)">',
            details={"printer": "<svg onload=alert(3)>"},
        )
    ]
    summary = compute_summary(checks)
    report = DiagnosticReport(
        schema_version="1.0.0",
        report_id="00000000-0000-0000-0000-000000000000",
        collected_at="2026-12-10T12:00:00Z",
        unit_code="DEMO",
        sanitized=False,
        host=host,
        summary=summary,
        checks=checks,
    )
    html_doc = render_html_report(report)
    assert "<script>alert(1)</script>" not in html_doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_doc
    assert '<img src=x onerror="alert(2)">' not in html_doc
    assert "<svg onload=alert(3)>" not in html_doc
