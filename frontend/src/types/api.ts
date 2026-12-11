export type OverallStatus = 'healthy' | 'warning' | 'critical';
export type CheckStatus = 'pass' | 'warn' | 'fail' | 'skip';

export interface User {
  id: string;
  name: string;
  email: string;
  role: 'admin' | 'technician';
}

export interface Unit {
  id: string;
  code: string;
  name: string;
  description: string | null;
  created_at: string;
}

export interface ApiKeyItem {
  id: string;
  label: string;
  key_prefix: string;
  active: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface ReportSummary {
  health_score: number;
  overall_status: OverallStatus;
  total_checks: number;
  passed: number;
  warnings: number;
  failed: number;
  skipped: number;
}

export interface DiagnosticReportRow {
  id: string;
  external_report_id: string;
  schema_version?: string;
  hostname: string;
  machine_id?: string;
  unit_code: string | null;
  unit_name: string | null;
  os_name: string;
  os_version: string;
  architecture?: string;
  uptime_seconds?: number;
  sanitized: boolean;
  health_score: number;
  overall_status: OverallStatus;
  summary_json: ReportSummary;
  source_type: 'cli_upload' | 'manual_import' | 'seed';
  collected_at: string;
  ingested_at: string;
}

export interface DiagnosticCheckRow {
  id: string;
  category: string;
  check_name: string;
  status: CheckStatus;
  metric_value: string | null;
  metric_unit: string | null;
  message: string;
  details_json: Record<string, unknown>;
  duration_ms: number;
}

export interface ReportDetailResponse {
  report: DiagnosticReportRow;
  checks: DiagnosticCheckRow[];
  hostHistory: Array<{
    id: string;
    health_score: number;
    overall_status: OverallStatus;
    collected_at: string;
  }>;
}

export interface AnalyticsOverview {
  windowDays: number;
  kpis: {
    total_reports: number;
    total_hosts: number;
    avg_health_score: number;
    healthy_count: number;
    warning_count: number;
    critical_count: number;
  };
  topFailures: Array<{
    category: string;
    check_name: string;
    issue_count: number;
    fail_count: number;
    warn_count: number;
  }>;
  trend: Array<{
    day: string;
    total: number;
    avg_score: number;
    critical_count: number;
  }>;
  attentionHosts: Array<{
    id: string;
    hostname: string;
    machine_id?: string;
    unit_code: string | null;
    health_score: number;
    overall_status: OverallStatus;
    collected_at: string;
  }>;
}

export interface PaginatedReports {
  items: DiagnosticReportRow[];
  pagination: {
    page: number;
    limit: number;
    total: number;
    totalPages: number;
  };
}
