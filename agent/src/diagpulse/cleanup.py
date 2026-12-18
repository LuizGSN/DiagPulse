"""Safe temporary file and technical cache cleanup with dry-run preview."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CleanupTarget:
    """Represents a single allowlisted temporary/cache directory."""

    label: str
    path: Path
    pattern: str = "*"
    min_age_hours: float = 24.0


@dataclass(slots=True)
class CleanupTargetResult:
    """Per-target cleanup accounting."""

    label: str
    path: str
    files_matched: int = 0
    files_removed: int = 0
    bytes_matched: int = 0
    bytes_freed: int = 0
    skipped_locked: int = 0


@dataclass(slots=True)
class CleanupReport:
    """Aggregated summary of a cleanup or dry-run scan."""

    dry_run: bool
    targets: list[CleanupTargetResult] = field(default_factory=list)

    @property
    def total_files_matched(self) -> int:
        return sum(t.files_matched for t in self.targets)

    @property
    def total_files_removed(self) -> int:
        return sum(t.files_removed for t in self.targets)

    @property
    def total_bytes_matched(self) -> int:
        return sum(t.bytes_matched for t in self.targets)

    @property
    def total_bytes_freed(self) -> int:
        return sum(t.bytes_freed for t in self.targets)

    @property
    def total_skipped_locked(self) -> int:
        return sum(t.skipped_locked for t in self.targets)


def format_bytes(num_bytes: int) -> str:
    """Format byte count as human-readable MB or GB."""
    if num_bytes >= 1024**3:
        return f"{num_bytes / (1024**3):.2f} GB"
    return f"{num_bytes / (1024**2):.2f} MB"


def default_windows_targets(min_age_hours: float = 24.0) -> list[CleanupTarget]:
    """Return safe, allowlisted Windows temp and browser cache directories."""
    targets: list[CleanupTarget] = []

    temp_env = os.environ.get("TEMP") or os.environ.get("TMP")
    if temp_env:
        targets.append(CleanupTarget("TEMP do usuario", Path(temp_env), min_age_hours=min_age_hours))

    windir = os.environ.get("WINDIR", r"C:\Windows")
    targets.append(CleanupTarget("Windows Temp", Path(windir) / "Temp", min_age_hours=min_age_hours))

    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        local_path = Path(local_app)
        targets.append(
            CleanupTarget(
                "Cache de Miniaturas (Explorer)",
                local_path / "Microsoft" / "Windows" / "Explorer",
                pattern="thumbcache_*.db",
                min_age_hours=0.0,
            )
        )
        for browser, rel_root in (
            ("Chrome", Path("Google") / "Chrome" / "User Data"),
            ("Edge", Path("Microsoft") / "Edge" / "User Data"),
        ):
            user_data = local_path / rel_root
            if not user_data.is_dir():
                continue
            for profile_dir in sorted(user_data.iterdir()):
                if not profile_dir.is_dir():
                    continue
                if profile_dir.name != "Default" and not profile_dir.name.startswith("Profile "):
                    continue
                for cache_sub in (
                    profile_dir / "Cache" / "Cache_Data",
                    profile_dir / "Code Cache",
                    profile_dir / "GPUCache",
                ):
                    if cache_sub.is_dir():
                        targets.append(
                            CleanupTarget(
                                f"Cache {browser} ({profile_dir.name}/{cache_sub.name})",
                                cache_sub,
                                min_age_hours=0.0,
                            )
                        )

    return targets


def run_cleanup(
    targets: list[CleanupTarget],
    dry_run: bool = True,
    now_ts: float | None = None,
) -> CleanupReport:
    """Scan and optionally delete old files strictly inside allowlisted target directories."""
    current_ts = now_ts if now_ts is not None else time.time()
    report = CleanupReport(dry_run=dry_run)

    for target in targets:
        res = CleanupTargetResult(label=target.label, path=str(target.path))
        if not target.path.is_dir():
            report.targets.append(res)
            continue

        try:
            root_resolved = target.path.resolve()
        except OSError:
            report.targets.append(res)
            continue

        cutoff_ts = current_ts - (max(0.0, target.min_age_hours) * 3600.0)
        iterator = (
            target.path.glob(target.pattern)
            if target.pattern != "*"
            else target.path.rglob("*")
        )

        for item in iterator:
            try:
                if item.is_symlink() or not item.is_file():
                    continue
                resolved = item.resolve()
                if not resolved.is_relative_to(root_resolved):
                    continue
                stat = item.stat()
            except OSError:
                continue

            if stat.st_mtime > cutoff_ts:
                continue

            res.files_matched += 1
            res.bytes_matched += stat.st_size

            if dry_run:
                continue

            try:
                item.unlink()
                res.files_removed += 1
                res.bytes_freed += stat.st_size
            except OSError:
                res.skipped_locked += 1

        report.targets.append(res)

    return report
