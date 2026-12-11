"""Unit tests for CLI execution, graceful error handling, and upload client."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from diagpulse.checks.base import run_check_safely
from diagpulse.cli import main
from diagpulse.models import CheckResult, DiagnosticReport, HostInfo, SummaryInfo
from diagpulse.uploader import UploadError, upload_report


def test_run_check_safely_handles_permission_error() -> None:
    def boom() -> CheckResult:
        raise PermissionError("access denied")

    res = run_check_safely("system", "disk_space_min", boom)
    assert res.status == "skip"
    assert "Permission denied" in res.message


def test_cli_run_creates_json_and_html(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_check = CheckResult(category="system", name="cpu_usage", status="pass", message="ok", metric_value=12.0, metric_unit="%")
    monkeypatch.setattr("diagpulse.cli.run_system_checks", lambda cfg, host: [fake_check])
    monkeypatch.setattr("diagpulse.cli.run_network_checks", lambda cfg: [])
    monkeypatch.setattr("diagpulse.cli.run_print_checks", lambda cfg: [])
    monkeypatch.setattr("diagpulse.cli.run_services_checks", lambda cfg: [])
    monkeypatch.setattr("diagpulse.cli.run_event_checks", lambda cfg: [])

    exit_code = main(["run", "--out-dir", str(tmp_path), "--unit", "LAB-01", "--sanitize"])
    assert exit_code == 0

    json_files = list((tmp_path / "LAB").glob("DIAGPULSE(WS-*).json"))
    if not json_files:
        json_files = list((tmp_path / "LAB").glob("DIAGPULSE(WS-*)_*.json"))
    html_files = list((tmp_path / "LAB").glob("DIAGPULSE(WS-*)_*.html"))
    assert len(json_files) == 1
    assert len(html_files) == 1

    payload = json.loads(json_files[0].read_text(encoding="utf-8"))
    assert payload["schema_version"] == "1.0.0"
    assert payload["unit_code"] == "LAB-01"
    assert payload["sanitized"] is True
    assert payload["host"]["hostname"].startswith("WS-")


def test_upload_report_requires_api_key_and_handles_401(monkeypatch: pytest.MonkeyPatch) -> None:
    report = DiagnosticReport(
        schema_version="1.0.0",
        report_id="11111111-1111-1111-1111-111111111111",
        collected_at="2026-12-10T12:00:00Z",
        unit_code=None,
        sanitized=False,
        host=HostInfo("HOST-1", "Windows", "11", "AMD64", 100),
        summary=SummaryInfo(100, "healthy", 1, 1, 0, 0, 0),
        checks=[],
    )

    with pytest.raises(UploadError, match="API key is required"):
        upload_report(report, "http://localhost:4000", "")

    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Unauthorized"
    monkeypatch.setattr("diagpulse.uploader.requests.post", lambda *a, **kw: mock_resp)

    with pytest.raises(UploadError, match="Authentication failed"):
        upload_report(report, "http://localhost:4000", "bad-key")
