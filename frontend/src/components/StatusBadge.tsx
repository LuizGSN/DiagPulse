import type { CheckStatus, OverallStatus } from '../types/api';

const LABELS: Record<OverallStatus | CheckStatus, string> = {
  healthy: 'Saudável',
  warning: 'Alerta',
  critical: 'Crítico',
  pass: 'OK',
  warn: 'Alerta',
  fail: 'Falha',
  skip: 'Ignorado',
};

export function StatusBadge({ status }: { status: OverallStatus | CheckStatus }) {
  return <span className={`badge badge-${status}`}>{LABELS[status] || status}</span>;
}
