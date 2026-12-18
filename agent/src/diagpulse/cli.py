"""Command-line interface for DiagPulse station diagnostics."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from diagpulse import SCHEMA_VERSION
from diagpulse.checks.events_check import run_event_checks
from diagpulse.checks.network_check import run_network_checks
from diagpulse.checks.print_check import run_print_checks
from diagpulse.checks.services_check import run_services_checks
from diagpulse.checks.system_check import collect_host_info, run_system_checks
from diagpulse.config import AgentConfig, ConfigError, load_config, validate_server_url, validate_unit_code
from diagpulse.models import DiagnosticReport, HostInfo
from diagpulse.output_layout import build_report_basename, resolve_report_output_dir
from diagpulse.reporters.html_reporter import write_html_report
from diagpulse.reporters.json_reporter import write_json_report
from diagpulse.sanitizer import pseudonymize_hostname, sanitize_report_data
from diagpulse.scoring import compute_summary
from diagpulse.sync import sync_directory
from diagpulse.uniqueness import ConflictError, check_identity_conflicts
from diagpulse.uploader import ConflictUploadError, UploadError, upload_report


def collect_report(
    config: AgentConfig,
    unit_override: str | None = None,
    sanitize: bool = False,
    host_override: HostInfo | None = None,
) -> DiagnosticReport:
    """Run all diagnostic modules and build a validated DiagnosticReport."""
    host = host_override or collect_host_info()

    checks = []
    checks.extend(run_system_checks(config, host))
    checks.extend(run_network_checks(config))
    checks.extend(run_print_checks(config))
    checks.extend(run_services_checks(config))
    checks.extend(run_event_checks(config))

    if sanitize:
        host, checks = sanitize_report_data(host, checks)

    summary = compute_summary(checks)
    unit_code = validate_unit_code(unit_override) if unit_override is not None else config.unit_code

    return DiagnosticReport(
        schema_version=SCHEMA_VERSION,
        report_id=str(uuid.uuid4()),
        collected_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        unit_code=unit_code,
        sanitized=sanitize,
        host=host,
        summary=summary,
        checks=checks,
    )


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="diagpulse",
        description="DiagPulse - Read-only Windows station diagnostics for IT Support.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_cmd = subparsers.add_parser("run", help="Run station diagnostic checks")
    run_cmd.add_argument("--config", type=str, default=None, help="Path to JSON configuration file")
    run_cmd.add_argument("--out-dir", type=str, default="output", help="Directory for JSON/HTML reports")
    run_cmd.add_argument("--unit", type=str, default=None, help="Override unit/sector code")
    run_cmd.add_argument(
        "--sanitize",
        action="store_true",
        help="Mask hostname, private IPs, and user paths for safe external sharing",
    )
    run_cmd.add_argument("--upload", action="store_true", help="Upload report to DiagPulse backend API")
    run_cmd.add_argument("--server", type=str, default=None, help="Override backend server URL")
    run_cmd.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Agent API key (falls back to DIAGPULSE_API_KEY env var)",
    )
    run_cmd.add_argument(
        "--allow-conflict",
        action="store_true",
        help="Allow saving report even if another machine in out-dir shares the same hostname or code",
    )

    sync_cmd = subparsers.add_parser("sync", help="Upload offline JSON reports from a folder to backend API")
    sync_cmd.add_argument("--source-dir", type=str, required=True, help="Root folder containing JSON reports")
    sync_cmd.add_argument("--config", type=str, default=None, help="Path to JSON configuration file")
    sync_cmd.add_argument("--server", type=str, default=None, help="Override backend server URL")
    sync_cmd.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Agent API key (falls back to DIAGPULSE_API_KEY env var)",
    )
    sync_cmd.add_argument(
        "--state-file",
        type=str,
        default=None,
        help="Optional local JSON state file to skip previously synced report_ids",
    )
    return parser


def _handle_sync(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
        raw_server = args.server or os.environ.get("DIAGPULSE_SERVER_URL") or config.server_url
        server_url = validate_server_url(raw_server)
    except ConfigError as exc:
        print(f"[DiagPulse] Configuration error: {exc}", file=sys.stderr)
        return 2

    api_key = args.api_key or os.environ.get("DIAGPULSE_API_KEY", "")
    state_path = Path(args.state_file) if args.state_file else None

    try:
        stats = sync_directory(
            source_dir=Path(args.source_dir),
            server_url=server_url,
            api_key=api_key,
            state_file=state_path,
        )
    except UploadError as exc:
        print(f"[DiagPulse] Sync failed: {exc}", file=sys.stderr)
        return 3

    for msg in stats.messages:
        print(msg)

    print(
        f"[DiagPulse] Sync complete | scanned={stats.scanned} uploaded={stats.uploaded} "
        f"deduplicated={stats.deduplicated} already_synced={stats.already_synced} "
        f"conflicts={stats.conflicts} skipped={stats.skipped_invalid} errors={stats.errors}"
    )
    return 5 if stats.errors > 0 else 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "sync":
        return _handle_sync(args)

    if args.command != "run":
        parser.print_help()
        return 1

    out_dir = Path(args.out_dir)

    try:
        config = load_config(args.config)
        server_url = validate_server_url(args.server) if args.server else config.server_url
        unit_code = validate_unit_code(args.unit) if args.unit is not None else config.unit_code
        host = collect_host_info()
        if not args.allow_conflict:
            effective_host = pseudonymize_hostname(host.hostname) if args.sanitize else host.hostname
            check_identity_conflicts(out_dir, host.machine_id, effective_host, unit_code)
        report = collect_report(
            config,
            unit_override=unit_code,
            sanitize=args.sanitize,
            host_override=host,
        )
    except ConfigError as exc:
        print(f"[DiagPulse] Configuration error: {exc}", file=sys.stderr)
        return 2
    except ConflictError as exc:
        print(f"[DiagPulse] CONFLITO DE NOMENCLATURA (409 - {exc.code}): {exc}", file=sys.stderr)
        return 4

    target_dir = resolve_report_output_dir(out_dir, report.unit_code)
    base_name = build_report_basename(report.host.hostname)
    json_path = write_json_report(report, target_dir / f"{base_name}.json")
    html_path = write_html_report(report, target_dir / f"{base_name}.html")

    print(
        f"[DiagPulse] Host={report.host.hostname} | MachineID={report.host.machine_id} | "
        f"Score={report.summary.health_score}/100 ({report.summary.overall_status.upper()}) | "
        f"Checks: {report.summary.passed} pass, {report.summary.warnings} warn, "
        f"{report.summary.failed} fail, {report.summary.skipped} skip"
    )
    print(f"[DiagPulse] JSON: {json_path.resolve()}")
    print(f"[DiagPulse] HTML: {html_path.resolve()}")

    if args.upload:
        api_key = args.api_key or os.environ.get("DIAGPULSE_API_KEY", "")
        try:
            res = upload_report(report, server_url=server_url, api_key=api_key)
            print(f"[DiagPulse] Uploaded successfully: {res}")
        except ConflictUploadError as exc:
            print(f"[DiagPulse] CONFLITO DE NOMENCLATURA (409): {exc}", file=sys.stderr)
            return 4
        except UploadError as exc:
            print(f"[DiagPulse] Upload failed: {exc}", file=sys.stderr)
            return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
