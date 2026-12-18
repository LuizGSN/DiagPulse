"""Tests for machine_id uniqueness and nomenclature conflict detection."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from jareiniciou.cli import main
from jareiniciou.models import CheckResult, DiagnosticReport, HostInfo, SummaryInfo
from jareiniciou.uniqueness import ConflictError, check_directory_conflicts
from jareiniciou.uploader import ConflictUploadError, upload_report


def _make_report(hostname: str, machine_id: str, unit_code: str | None) -> DiagnosticReport:
    return DiagnosticReport(
        schema_version="1.0.0",
        report_id="22222222-2222-4222-8222-222222222222",
        collected_at="2026-12-11T12:00:00Z",
        unit_code=unit_code,
        sanitized=False,
        host=HostInfo(hostname, "Windows", "11", "AMD64", 100, machine_id=machine_id),
        summary=SummaryInfo(100, "healthy", 1, 1, 0, 0, 0),
        checks=[CheckResult(category="system", name="cpu_usage", status="pass", message="ok")],
    )


def test_allows_same_machine_id_to_reuse_hostname_and_code(tmp_path: Path) -> None:
    existing = _make_report("RECEP-PC01", "MID-AAA111", "RECEP-PC01")
    (tmp_path / "jareiniciou-RECEP-PC01-20261211-100000.json").write_text(
        json.dumps(existing.to_dict()), encoding="utf-8"
    )
    current = _make_report("RECEP-PC01", "MID-AAA111", "RECEP-PC01")
    check_directory_conflicts(tmp_path, current)


def test_blocks_different_machine_with_same_hostname(tmp_path: Path) -> None:
    existing = _make_report("RECEP-PC01", "MID-AAA111", "RECEP-01")
    (tmp_path / "jareiniciou-RECEP-PC01-20261211-100000.json").write_text(
        json.dumps(existing.to_dict()), encoding="utf-8"
    )
    current = _make_report("RECEP-PC01", "MID-BBB222", "RECEP-02")
    with pytest.raises(ConflictError) as exc:
        check_directory_conflicts(tmp_path, current)
    assert exc.value.code == "HOSTNAME_CONFLICT"


def test_blocks_different_machine_with_same_unit_code(tmp_path: Path) -> None:
    existing = _make_report("PC-01", "MID-AAA111", "COLETA-01")
    (tmp_path / "jareiniciou-PC-01-20261211-100000.json").write_text(
        json.dumps(existing.to_dict()), encoding="utf-8"
    )
    current = _make_report("PC-02", "MID-BBB222", "COLETA-01")
    with pytest.raises(ConflictError) as exc:
        check_directory_conflicts(tmp_path, current)
    assert exc.value.code == "UNIT_CODE_CONFLICT"


def test_cli_returns_exit_code_4_and_writes_no_file_on_conflict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    existing = _make_report("PC-01", "MID-AAA111", "LAB-01")
    existing_file = tmp_path / "jareiniciou-PC-01-20261211-100000.json"
    existing_file.write_text(json.dumps(existing.to_dict()), encoding="utf-8")

    monkeypatch.setattr(
        "jareiniciou.cli.collect_host_info",
        lambda: HostInfo("PC-02", "Windows", "11", "AMD64", 100, machine_id="MID-BBB222"),
    )
    monkeypatch.setattr(
        "jareiniciou.cli.run_system_checks",
        lambda cfg, host: [CheckResult(category="system", name="cpu_usage", status="pass", message="ok")],
    )
    monkeypatch.setattr("jareiniciou.cli.run_network_checks", lambda cfg: [])
    monkeypatch.setattr("jareiniciou.cli.run_print_checks", lambda cfg: [])
    monkeypatch.setattr("jareiniciou.cli.run_services_checks", lambda cfg: [])
    monkeypatch.setattr("jareiniciou.cli.run_event_checks", lambda cfg: [])

    exit_code = main(["run", "--out-dir", str(tmp_path), "--unit", "LAB-01"])
    assert exit_code == 4
    assert list(tmp_path.glob("*.json")) == [existing_file]


def test_upload_raises_conflict_upload_error_on_409(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_resp = MagicMock()
    mock_resp.status_code = 409
    mock_resp.json.return_value = {"error": "Conflito de nomenclatura: hostname duplicado"}
    monkeypatch.setattr("jareiniciou.uploader.requests.post", lambda *a, **kw: mock_resp)

    report = _make_report("PC-01", "MID-AAA111", "LAB-01")
    with pytest.raises(ConflictUploadError, match="Conflito de nomenclatura"):
        upload_report(report, "http://localhost:4000", "dp_test_key_1234567890")


def test_detects_conflict_recursively_across_unit_subfolders(tmp_path: Path) -> None:
    nested = tmp_path / "MATRIZ" / "TI"
    nested.mkdir(parents=True)
    existing = _make_report("ER-MATRIZ-01", "MID-AAA111", "MATRIZ-TI-01")
    (nested / "JAREINICIOU(ER-MATRIZ-01)_20261211-1400.json").write_text(
        json.dumps(existing.to_dict()), encoding="utf-8"
    )

    current = _make_report("ER-MATRIZ-01", "MID-BBB222", "FILIAL-TI-01")
    with pytest.raises(ConflictError) as exc:
        check_directory_conflicts(tmp_path, current)
    assert exc.value.code == "HOSTNAME_CONFLICT"

