import { request } from "./client";

export interface AdminOverview {
  users: number | null;
  activeAccounts: number | null;
  activeUsers30d: number | null;
  cases: number | null;
  documents: number | null;
  catalogDocuments: number | null;
  services: Record<string, string>;
  serverTime?: string;
  errorCount?: number;
  notifications: Array<{ id: string; title: string; resource: string; createdAt: string }>;
  notificationKind: string;
}

export interface AdminErrorItem {
  id: string;
  source: string;
  level: "critical" | "warning" | "info";
  message: string;
  path?: string;
  details?: string;
  timestamp: string;
}

export interface AutoFixAction {
  source: string;
  target: string;
  status: string;
  detail: string;
}

export interface AutoFixReport {
  ran_at: string | null;
  attempted: number;
  fixed: number;
  failed: number;
  actions: AutoFixAction[];
}

export interface AdminDataAnalytics {
  catalogByCategory: Record<string, number>;
  totalCatalogAssets: number;
  casesByStatus: Record<string, number>;
  totalCases: number;
  recentCases30d: number;
}

export interface AdminCustomerAnalytics {
  customersByProfessionalRole: Record<string, number>;
  customersByRole: Record<string, number>;
  verificationSplit: Record<string, number>;
  activitySplit: Record<string, number>;
  recentSignups30d: number;
  activePercentage: number;
  verifiedPercentage: number;
  avgCasesPerCustomer: number;
}

export interface AdminAnalyticsResponse {
  dataAnalytics: AdminDataAnalytics;
  customerAnalytics: AdminCustomerAnalytics;
}

export interface AdminTrendPoint {
  date: string; registrations: number; cases: number; documents: number; activity: number;
}
export interface ApiPerformance { days: number; sample_count: number; request_volume: number; success_count: number; error_count: number; average_latency_ms: number | null; p50_ms: number | null; p95_ms: number | null; p99_ms: number | null; daily: Array<{ date: string; requests: number; average_latency_ms: number }>; status_codes: Array<{ status: number; count: number }>; services: Array<{ route: string; requests: number; errors: number; error_rate: number }> }

export interface CustomerItem {
  id: string;
  email: string;
  fullName: string;
  role: string;
  professionalRole: string;
  isActive: boolean;
  isVerified: boolean;
  phone: string | null;
  casesCount: number;
  documentsCount: number;
  createdAt: string | null;
  updatedAt: string | null;
}

export interface CustomerListResponse {
  total: number;
  items: CustomerItem[];
  limit: number;
  offset: number;
}

export interface ApiHealthItem {
  name: string;
  path: string;
  method: string;
  status: "operational" | "degraded" | "unavailable" | "offline";
  latencyMs: number;
  statusCode: number;
  description: string;
}

export const adminApi = {
  overview: () => request<AdminOverview>("/admin/overview"),
  analytics: () => request<AdminAnalyticsResponse>("/admin/analytics"),
  trends: (days: 7 | 30 | 90) => request<{ days: number; items: AdminTrendPoint[] }>(`/admin/analytics/trends?days=${days}`),
  performance: (days: 7 | 30 | 90) => request<ApiPerformance>(`/admin/analytics/performance?days=${days}`),
  customers: (params: { search?: string; role?: string; professionalRole?: string; isActive?: boolean; limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.search?.trim()) qs.set("search", params.search.trim());
    if (params.role) qs.set("role", params.role);
    if (params.professionalRole) qs.set("professional_role", params.professionalRole);
    if (typeof params.isActive === "boolean") qs.set("is_active", String(params.isActive));
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset) qs.set("offset", String(params.offset));
    const query = qs.toString();
    return request<CustomerListResponse>(`/admin/customers${query ? `?${query}` : ""}`);
  },
  updateCustomerStatus: (userId: string, isActive: boolean) =>
    request<{ id: string; email: string; isActive: boolean; message: string }>(`/admin/customers/${userId}/status`, {
      method: "PATCH",
      body: { is_active: isActive },
    }),
  apisStatus: () => request<ApiHealthItem[]>("/admin/apis/status"),
  errors: () => request<AdminErrorItem[]>("/admin/errors"),
  remediationStatus: () => request<AutoFixReport>("/admin/errors/remediation-status"),
  autoFixErrors: () => request<{ report: AutoFixReport; errors: AdminErrorItem[] }>("/admin/errors/auto-fix", { method: "POST" }),
};
