"""Unit tests for JaReiniciou batch report folder synchronizer."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from jareiniciou.cli import main
from jareiniciou.sync import sync_directory
from jareiniciou.uploader import UploadError


def _sample_report(report_id: str, hostname: str, unit_code: str) -> dict[str, object]:
    return {
        "schema_version": "1.0.0",
        "report_id": report_id,
        "collected_at": "2026-12-18T12:00:00Z",
        "unit_code": unit_code,
        "sanitized": False,
        "host": {
            "hostname": hostname,
            "machine_id": f"MID-{hostname}",
            "os_name": "Windows",
            "os_version": "11",
            "architecture": "AMD64",
            "uptime_seconds": 100,
        },
        "summary": {
            "health_score": 100,
            "overall_status": "healthy",
            "total_checks": 1,
            "passed": 1,
            "warnings": 0,
            "failed": 0,
            "skipped": 0,
        },
        "checks": [
            {
                "category": "system",
                "name": "cpu_usage",
                "status": "pass",
                "message": "ok",
            }
        ],
    }


def test_sync_directory_uploads_nested_reports_and_tracks_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nested = tmp_path / "Relatorios" / "MATRIZ" / "TI"
    nested.mkdir(parents=True)
    report_path = nested / "JAREINICIOU(PC-01)_20261218-1200.json"
    report_path.write_text(
        json.dumps(_sample_report("11111111-1111-4111-8111-111111111111", "PC-01", "MATRIZ-TI-01")),
        encoding="utf-8",
    )
    (nested / "ignored.json").write_text('{"hello": "world"}', encoding="utf-8")

    state_file = tmp_path / "sync_state.json"

    resp = MagicMock()
    resp.status_code = 201
    post_mock = MagicMock(return_value=resp)
    monkeypatch.setattr("jareiniciou.sync.requests.post", post_mock)

    first = sync_directory(
        source_dir=tmp_path / "Relatorios",
        server_url="http://localhost:4000",
        api_key="dp_valid_key_12345678",
        state_file=state_file,
    )
    assert first.scanned == 2
    assert first.uploaded == 1
    assert first.skipped_invalid == 1
    assert first.errors == 0
    assert post_mock.call_count == 1

    # Second run skips the already-synced report_id without hitting the API again
    second = sync_directory(
        source_dir=tmp_path / "Relatorios",
        server_url="http://localhost:4000",
        api_key="dp_valid_key_12345678",
        state_file=state_file,
    )
    assert second.already_synced == 1
    assert second.uploaded == 0
    assert post_mock.call_count == 1


def test_sync_directory_records_409_conflict_without_stopping_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rel = tmp_path / "Relatorios"
    rel.mkdir()
    (rel / "r1.json").write_text(
        json.dumps(_sample_report("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "PC-A", "U-01")),
        encoding="utf-8",
    )
    (rel / "r2.json").write_text(
        json.dumps(_sample_report("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "PC-B", "U-02")),
        encoding="utf-8",
    )

    r_conflict = MagicMock(status_code=409)
    r_conflict.json.return_value = {"error": "Conflito de nomenclatura"}
    r_ok = MagicMock(status_code=201)

    monkeypatch.setattr("jareiniciou.sync.requests.post", MagicMock(side_effect=[r_conflict, r_ok]))

    stats = sync_directory(
        source_dir=rel,
        server_url="http://localhost:4000",
        api_key="dp_valid_key_12345678",
    )
    assert stats.conflicts == 1
    assert stats.uploaded == 1
    assert stats.errors == 0


def test_sync_fails_immediately_on_401(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rel = tmp_path / "Relatorios"
    rel.mkdir()
    (rel / "r1.json").write_text(
        json.dumps(_sample_report("cccccccc-cccc-4ccc-8ccc-cccccccccccc", "PC-C", "U-03")),
        encoding="utf-8",
    )
    monkeypatch.setattr("jareiniciou.sync.requests.post", MagicMock(return_value=MagicMock(status_code=401)))

    with pytest.raises(UploadError, match="Authentication failed"):
        sync_directory(rel, "http://localhost:4000", "dp_bad_key_12345678")


def test_cli_sync_command_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rel = tmp_path / "Relatorios"
    rel.mkdir()
    (rel / "r1.json").write_text(
        json.dumps(_sample_report("dddddddd-dddd-4ddd-8ddd-dddddddddddd", "PC-D", "U-04")),
        encoding="utf-8",
    )
    monkeypatch.setattr("jareiniciou.sync.requests.post", MagicMock(return_value=MagicMock(status_code=200)))

    code = main(
        [
            "sync",
            "--source-dir",
            str(rel),
            "--server",
            "http://localhost:4000",
            "--api-key",
            "dp_valid_key_12345678",
        ]
    )
    assert code == 0
