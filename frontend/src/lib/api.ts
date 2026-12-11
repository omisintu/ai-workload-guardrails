import axios, { AxiosInstance } from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '';
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || 'demo-key';

let api: AxiosInstance;

function getApiInstance(): AxiosInstance {
  if (!api) {
    if (!API_BASE_URL) {
      throw new Error('NEXT_PUBLIC_API_URL environment variable is required');
    }
    
    api = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${API_KEY}`,
      },
    });
  }
  return api;
}

export interface MetricsSummary {
  total_requests_today: number;
  allowed_requests_today: number;
  blocked_requests_today: number;
  shadow_violations_today: number;
  total_spend_today_usd: number;
  total_spend_month_usd: number;
  active_tripped_sessions: number;
  sts_credentials_issued_today: number;
  policies_count: number;
  tenants_count: number;
}

export interface AuditLogEntry {
  id: string;
  tenant_id: string;
  agent_id: string | null;
  session_id: string | null;
  event_type: string;
  details: Record<string, any>;
  created_at: string;
}

export interface AuditLogResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PolicyConfig {
  enforcement_mode: 'shadow' | 'enforce';
  daily_budget_usd: number;
  monthly_budget_usd: number;
  max_session_cost_usd: number;
  max_iterations: number;
  max_identical_calls: number;
  allowed_models: string[];
  allowed_aws_role_arns: string[];
}

export interface Policy {
  id: string;
  tenant_id: string;
  name: string;
  config: PolicyConfig;
  active: boolean;
  created_at: string;
  updated_at: string;
}

export const apiClient = {
  // Metrics
  async getMetricsSummary(): Promise<MetricsSummary> {
    const response = await getApiInstance().get<MetricsSummary>('/v1/admin/metrics/summary');
    return response.data;
  },

  // Audit logs
  async getAuditLogs(
    page: number = 1,
    pageSize: number = 50,
    filters?: {
      eventType?: string;
      agentId?: string;
      sessionId?: string;
      daysBack?: number;
    }
  ): Promise<AuditLogResponse> {
    const params = new URLSearchParams();
    params.append('page', page.toString());
    params.append('page_size', pageSize.toString());
    if (filters?.eventType) params.append('event_type', filters.eventType);
    if (filters?.agentId) params.append('agent_id', filters.agentId);
    if (filters?.sessionId) params.append('session_id', filters.sessionId);
    if (filters?.daysBack) params.append('days_back', filters.daysBack.toString());

    const response = await getApiInstance().get<AuditLogResponse>('/v1/admin/audit-logs', { params });
    return response.data;
  },

  // Policies
  async getPolicies(): Promise<Policy[]> {
    const response = await getApiInstance().get<Policy[]>('/v1/admin/policies');
    return response.data;
  },

  async getPolicy(policyId: string): Promise<Policy> {
    const response = await getApiInstance().get<Policy>(`/v1/admin/policies/${policyId}`);
    return response.data;
  },

  async createPolicy(name: string, config: PolicyConfig): Promise<Policy> {
    const response = await getApiInstance().post<Policy>('/v1/admin/policies', { name, config });
    return response.data;
  },

  async updatePolicy(policyId: string, updates: Partial<{ name: string; config: PolicyConfig; active: boolean }>): Promise<Policy> {
    const response = await getApiInstance().patch<Policy>(`/v1/admin/policies/${policyId}`, updates);
    return response.data;
  },

  async deletePolicy(policyId: string): Promise<void> {
    await getApiInstance().delete(`/v1/admin/policies/${policyId}`);
  },
};
