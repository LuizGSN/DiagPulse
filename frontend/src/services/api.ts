import type {
  AnalyticsOverview,
  ApiKeyItem,
  PaginatedReports,
  ReportDetailResponse,
  Unit,
  User,
} from '../types/api';

const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:4000/api/v1').replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(status: number, message: string, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

let onUnauthorizedCallback: (() => void) | null = null;

export function setUnauthorizedHandler(cb: () => void) {
  onUnauthorizedCallback = cb;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('jareiniciou_token');
  const headers = new Headers(options.headers);

  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (res.status === 401 && onUnauthorizedCallback && !path.startsWith('/auth/login')) {
    onUnauthorizedCallback();
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new ApiError(res.status, data.error || `Request failed (${res.status})`, data.code);
  }
  return data as T;
}

export const api = {
  login(email: string, password: string) {
    return request<{ token: string; user: User }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },
  me() {
    return request<{ user: User }>('/auth/me');
  },
  getOverview(days = 14) {
    return request<AnalyticsOverview>(`/analytics/overview?days=${days}`);
  },
  listReports(params: { page?: number; limit?: number; status?: string; unit_code?: string; hostname?: string }) {
    const query = new URLSearchParams();
    if (params.page) query.set('page', String(params.page));
    if (params.limit) query.set('limit', String(params.limit));
    if (params.status) query.set('status', params.status);
    if (params.unit_code) query.set('unit_code', params.unit_code);
    if (params.hostname) query.set('hostname', params.hostname);
    return request<PaginatedReports>(`/reports?${query.toString()}`);
  },
  getReportDetail(id: string) {
    return request<ReportDetailResponse>(`/reports/${id}`);
  },
  importReportJson(payload: unknown) {
    return request<{ report: { id: string }; deduplicated: boolean }>('/reports/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  listUnits() {
    return request<{ items: Unit[] }>('/units');
  },
  createUnit(payload: { code: string; name: string; description?: string }) {
    return request<{ item: Unit }>('/units', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
  listApiKeys() {
    return request<{ items: ApiKeyItem[] }>('/api-keys');
  },
  createApiKey(label: string) {
    return request<{ item: ApiKeyItem; apiKey: string }>('/api-keys', {
      method: 'POST',
      body: JSON.stringify({ label }),
    });
  },
  revokeApiKey(id: string) {
    return request<{ item: ApiKeyItem }>(`/api-keys/${id}`, {
      method: 'DELETE',
    });
  },
};
