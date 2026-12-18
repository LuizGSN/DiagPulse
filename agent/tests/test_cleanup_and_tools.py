"""Tests for safe cleanup, DNS reset helper, and hardware/setup CLI options."""

from __future__ import annotations

import os
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from jareiniciou.cleanup import CleanupTarget, format_bytes, run_cleanup
from jareiniciou.cli import main
from jareiniciou.config import AgentConfig
from jareiniciou.models import CheckResult
from jareiniciou.network_fix import flush_dns_and_retest


def test_cleanup_dry_run_and_delete_respects_min_age(tmp_path: Path) -> None:
    cache_dir = tmp_path / "temp"
    cache_dir.mkdir()
    old_file = cache_dir / "old.tmp"
    new_file = cache_dir / "new.tmp"
    old_file.write_bytes(b"x" * 2048)
    new_file.write_bytes(b"y" * 1024)

    now = time.time()
    os.utime(old_file, (now - 72 * 3600, now - 72 * 3600))
    os.utime(new_file, (now - 60, now - 60))

    targets = [CleanupTarget("Temp Test", cache_dir, min_age_hours=24.0)]

    preview = run_cleanup(targets, dry_run=True, now_ts=now)
    assert preview.total_files_matched == 1
    assert preview.total_files_removed == 0
    assert preview.total_bytes_matched == 2048
    assert old_file.exists()

    applied = run_cleanup(targets, dry_run=False, now_ts=now)
    assert applied.total_files_removed == 1
    assert applied.total_bytes_freed == 2048
    assert not old_file.exists()
    assert new_file.exists()
    assert format_bytes(1024 * 1024 * 2) == "2.00 MB"


def test_flush_dns_and_retest_returns_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_proc = MagicMock(returncode=0, stdout="Successfully flushed the DNS Resolver Cache.", stderr="")
    monkeypatch.setattr("jareiniciou.network_fix.platform.system", lambda: "Windows")
    monkeypatch.setattr("jareiniciou.network_fix.run_subprocess_safe", lambda *a, **kw: fake_proc)
    monkeypatch.setattr(
        "jareiniciou.network_fix._check_dns_targets",
        lambda cfg: CheckResult("network", "dns_resolution", "pass", "ok"),
    )
    monkeypatch.setattr(
        "jareiniciou.network_fix._check_tcp_targets",
        lambda targets: CheckResult("network", "tcp_connectivity", "pass", "ok"),
    )

    res = flush_dns_and_retest(AgentConfig())
    assert res.flushed is True
    assert len(res.checks) == 2


def test_cli_clean_dry_run_command(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "cache"
    cache.mkdir()
    f = cache / "stale.tmp"
    f.write_bytes(b"a" * 512)
    monkeypatch.setattr(
        "jareiniciou.cli.default_windows_targets",
        lambda min_age_hours=24.0: [CleanupTarget("Mock", cache, min_age_hours=0.0)],
    )

    assert main(["clean", "--dry-run"]) == 0
    assert f.exists()
