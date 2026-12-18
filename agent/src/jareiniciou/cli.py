"""Command-line interface for JaReiniciou station diagnostics."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from jareiniciou import SCHEMA_VERSION
from jareiniciou.checks.events_check import run_event_checks
from jareiniciou.checks.hardware_check import run_hardware_checks
from jareiniciou.checks.network_check import run_network_checks
from jareiniciou.checks.print_check import run_print_checks
from jareiniciou.checks.services_check import run_services_checks
from jareiniciou.checks.setup_check import run_setup_checks
from jareiniciou.checks.system_check import collect_host_info, run_system_checks
from jareiniciou.cleanup import default_windows_targets, format_bytes, run_cleanup
from jareiniciou.config import AgentConfig, ConfigError, load_config, validate_server_url, validate_unit_code
from jareiniciou.models import DiagnosticReport, HostInfo
from jareiniciou.network_fix import flush_dns_and_retest
from jareiniciou.output_layout import (
    build_report_basename,
    remove_previous_reports_for_machine,
    resolve_report_output_dir,
)
from jareiniciou.print_fix import clean_orphan_printer_drivers, fix_print_spooler
from jareiniciou.reporters.html_reporter import write_html_report
from jareiniciou.reporters.json_reporter import write_json_report
from jareiniciou.sanitizer import pseudonymize_hostname, sanitize_report_data
from jareiniciou.scoring import compute_summary
from jareiniciou.sync import sync_directory
from jareiniciou.uniqueness import ConflictError, check_identity_conflicts
from jareiniciou.uploader import ConflictUploadError, UploadError, upload_report


def collect_report(
    config: AgentConfig,
    unit_override: str | None = None,
    sanitize: bool = False,
    host_override: HostInfo | None = None,
    profile: str = "full",
) -> DiagnosticReport:
    """Run diagnostic modules and build a validated DiagnosticReport."""
    host = host_override or collect_host_info()

    checks = []
    checks.extend(run_system_checks(config, host))
    checks.extend(run_hardware_checks())
    checks.extend(run_network_checks(config))
    checks.extend(run_print_checks(config))
    checks.extend(run_services_checks(config))
    if profile == "setup":
        checks.extend(run_setup_checks())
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
        prog="jareiniciou",
        description="JaReiniciou - Read-only Windows station diagnostics for IT Support.",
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
    run_cmd.add_argument("--upload", action="store_true", help="Upload report to JaReiniciou backend API")
    run_cmd.add_argument("--server", type=str, default=None, help="Override backend server URL")
    run_cmd.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Agent API key (falls back to JAREINICIOU_API_KEY env var)",
    )
    run_cmd.add_argument(
        "--allow-conflict",
        action="store_true",
        help="Allow saving report even if another machine in out-dir shares the same hostname or code",
    )
    run_cmd.add_argument(
        "--profile",
        choices=("full", "setup"),
        default="full",
        help="Diagnostic profile: 'full' (default) or 'setup' (includes domain/default printer checklist)",
    )

    clean_cmd = subparsers.add_parser("clean", help="Safely clean temporary files and browser caches")
    clean_cmd.add_argument("--dry-run", action="store_true", help="Preview files and space without deleting")
    clean_cmd.add_argument(
        "--min-age-hours",
        type=float,
        default=24.0,
        help="Only remove temp files older than this age in hours (default: 24)",
    )
    clean_cmd.add_argument("--yes", action="store_true", help="Proceed without interactive confirmation")

    dns_cmd = subparsers.add_parser("fix-dns", help="Flush Windows DNS cache and re-test configured targets")
    dns_cmd.add_argument("--config", type=str, default=None, help="Path to JSON configuration file")

    subparsers.add_parser("fix-spooler", help="Stop Print Spooler, clear stuck jobs, and restart service")

    drv_cmd = subparsers.add_parser(
        "clean-print-drivers",
        help="List or remove unused/orphan Windows printer drivers",
    )
    drv_cmd.add_argument("--dry-run", action="store_true", help="Preview orphan drivers without removing")
    drv_cmd.add_argument("--yes", action="store_true", help="Proceed without interactive confirmation")

    sync_cmd = subparsers.add_parser("sync", help="Upload offline JSON reports from a folder to backend API")
    sync_cmd.add_argument("--source-dir", type=str, required=True, help="Root folder containing JSON reports")
    sync_cmd.add_argument("--config", type=str, default=None, help="Path to JSON configuration file")
    sync_cmd.add_argument("--server", type=str, default=None, help="Override backend server URL")
    sync_cmd.add_argument(
        "--api-key",
        type=str,
        default=None,
        help="Agent API key (falls back to JAREINICIOU_API_KEY env var)",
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
        raw_server = args.server or os.environ.get("JAREINICIOU_SERVER_URL") or config.server_url
        server_url = validate_server_url(raw_server)
    except ConfigError as exc:
        print(f"[JaReiniciou?] Configuration error: {exc}", file=sys.stderr)
        return 2

    api_key = args.api_key or os.environ.get("JAREINICIOU_API_KEY", "")
    state_path = Path(args.state_file) if args.state_file else None

    try:
        stats = sync_directory(
            source_dir=Path(args.source_dir),
            server_url=server_url,
            api_key=api_key,
            state_file=state_path,
        )
    except UploadError as exc:
        print(f"[JaReiniciou?] Sync failed: {exc}", file=sys.stderr)
        return 3

    for msg in stats.messages:
        print(msg)

    print(
        f"[JaReiniciou?] Sync complete | scanned={stats.scanned} uploaded={stats.uploaded} "
        f"deduplicated={stats.deduplicated} already_synced={stats.already_synced} "
        f"conflicts={stats.conflicts} skipped={stats.skipped_invalid} errors={stats.errors}"
    )
    return 5 if stats.errors > 0 else 0


def _handle_clean(args: argparse.Namespace) -> int:
    targets = default_windows_targets(min_age_hours=max(0.0, args.min_age_hours))

    if args.dry_run:
        preview = run_cleanup(targets, dry_run=True)
        print("[JaReiniciou?] PREVIEW DE LIMPEZA (nenhum arquivo foi apagado):")
        for item in preview.targets:
            if item.files_matched > 0:
                print(f"  - {item.label}: {item.files_matched} arq. ({format_bytes(item.bytes_matched)})")
        print(
            f"[JaReiniciou?] Total elegivel: {preview.total_files_matched} arquivo(s) | "
            f"{format_bytes(preview.total_bytes_matched)}"
        )
        return 0

    if not args.yes:
        preview = run_cleanup(targets, dry_run=True)
        print(
            f"[JaReiniciou?] {preview.total_files_matched} arquivo(s) "
            f"({format_bytes(preview.total_bytes_matched)}) podem ser limpos."
        )
        answer = input("Confirmar limpeza segura agora? [s/N]: ").strip().lower()
        if answer not in ("s", "sim", "y", "yes"):
            print("[JaReiniciou?] Limpeza cancelada.")
            return 0

    result = run_cleanup(targets, dry_run=False)
    for item in result.targets:
        if item.files_removed > 0 or item.skipped_locked > 0:
            print(
                f"  - {item.label}: {item.files_removed} removido(s) "
                f"({format_bytes(item.bytes_freed)}), {item.skipped_locked} em uso"
            )
    print(
        f"[JaReiniciou?] Limpeza concluida | removidos={result.total_files_removed} | "
        f"liberado={format_bytes(result.total_bytes_freed)} | em_uso={result.total_skipped_locked}"
    )
    return 0


def _handle_fix_dns(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"[JaReiniciou?] Configuration error: {exc}", file=sys.stderr)
        return 2

    res = flush_dns_and_retest(config)
    print(f"[JaReiniciou?] DNS flush ({'OK' if res.flushed else 'INFO'}): {res.flush_message}")
    has_fail = False
    for check in res.checks:
        print(f"  - [{check.status.upper()}] {check.name}: {check.message}")
        if check.status == "fail":
            has_fail = True
    return 1 if has_fail else 0


def _handle_fix_spooler() -> int:
    res = fix_print_spooler()
    print(f"[JaReiniciou?] Spooler: {res.message}")
    if res.bytes_freed > 0:
        print(f"  - Espaco liberado na fila: {format_bytes(res.bytes_freed)}")
    return 0 if (res.stopped_ok and res.started_ok) else 1


def _handle_clean_print_drivers(args: argparse.Namespace) -> int:
    preview = clean_orphan_printer_drivers(dry_run=True)
    if preview.message:
        print(f"[JaReiniciou?] Impressao: {preview.message}", file=sys.stderr)
        return 1

    print("[JaReiniciou?] PREVIEW DE IMPRESSAO (nenhum driver foi removido):")
    if preview.flagged_printers:
        print(f"  - Impressoras com alerta/erro ({len(preview.flagged_printers)}):")
        for name in preview.flagged_printers:
            print(f"      * {name}")
    if preview.unused_drivers:
        print(f"  - Drivers orfaos sem impressora vinculada ({len(preview.unused_drivers)}):")
        for name in preview.unused_drivers:
            print(f"      * {name}")
    else:
        print("  - Nenhum driver orfao elegivel para remocao.")
        return 0

    if args.dry_run:
        return 0

    if not args.yes:
        answer = input("Remover os drivers orfaos listados acima? [s/N]: ").strip().lower()
        if answer not in ("s", "sim", "y", "yes"):
            print("[JaReiniciou?] Remocao cancelada.")
            return 0

    result = clean_orphan_printer_drivers(dry_run=False)
    print(
        f"[JaReiniciou?] Limpeza de drivers concluida | removidos={len(result.removed_drivers)} | "
        f"falhas={len(result.failed_drivers)}"
    )
    if result.failed_drivers:
        print(f"  - Nao foi possivel remover (em uso ou sem elevacao): {', '.join(result.failed_drivers)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(errors="replace")
            except Exception:  # noqa: BLE001
                pass

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "sync":
        return _handle_sync(args)
    if args.command == "clean":
        return _handle_clean(args)
    if args.command == "fix-dns":
        return _handle_fix_dns(args)
    if args.command == "fix-spooler":
        return _handle_fix_spooler()
    if args.command == "clean-print-drivers":
        return _handle_clean_print_drivers(args)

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
            profile=args.profile,
        )
    except ConfigError as exc:
        print(f"[JaReiniciou?] Configuration error: {exc}", file=sys.stderr)
        return 2
    except ConflictError as exc:
        print(f"[JaReiniciou?] CONFLITO DE NOMENCLATURA (409 - {exc.code}): {exc}", file=sys.stderr)
        return 4

    target_dir = resolve_report_output_dir(out_dir, report.unit_code)
    base_name = build_report_basename(report.host.hostname, unit_code=report.unit_code)
    json_path = target_dir / f"{base_name}.json"
    html_path = target_dir / f"{base_name}.html"
    remove_previous_reports_for_machine(out_dir, report.host.machine_id, json_path)
    json_path = write_json_report(report, json_path)
    html_path = write_html_report(report, html_path)

    print(
        f"[JaReiniciou?] Host={report.host.hostname} | MachineID={report.host.machine_id} | "
        f"Score={report.summary.health_score}/100 ({report.summary.overall_status.upper()}) | "
        f"Checks: {report.summary.passed} pass, {report.summary.warnings} warn, "
        f"{report.summary.failed} fail, {report.summary.skipped} skip"
    )
    print(f"[JaReiniciou?] JSON: {json_path.resolve()}")
    print(f"[JaReiniciou?] HTML: {html_path.resolve()}")

    if args.upload:
        api_key = args.api_key or os.environ.get("JAREINICIOU_API_KEY", "")
        try:
            res = upload_report(report, server_url=server_url, api_key=api_key)
            print(f"[JaReiniciou?] Uploaded successfully: {res}")
        except ConflictUploadError as exc:
            print(f"[JaReiniciou?] CONFLITO DE NOMENCLATURA (409): {exc}", file=sys.stderr)
            return 4
        except UploadError as exc:
            print(f"[JaReiniciou?] Upload failed: {exc}", file=sys.stderr)
            return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
