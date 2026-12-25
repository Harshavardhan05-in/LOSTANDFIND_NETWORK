import { api } from './api';

export interface AdminUserUpdate {
  role?: string;
  status?: string;
  email_verified?: boolean;
  phone_verified?: boolean;
  reason: string;
}

export interface OfficerCreatePayload {
  email: string;
  password: string;
  first_name: string;
  last_name: string;
  phone?: string;
  badge_number?: string;
  station: string;
  district: string;
  state: string;
  organization_id?: string;
}

export interface OfficerUpdatePayload {
  badge_number?: string;
  station?: string;
  district?: string;
  state?: string;
  phone?: string;
  is_available?: boolean;
  status?: string;
  max_active_cases?: number;
}

export interface PlatformSettingsPayload {
  vision_weight: number;
  text_weight: number;
  geo_weight: number;
  time_weight: number;
  alert_threshold: number;
  officer_radius_km: number;
  escrow_fee_percent: number;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface AuditLogEntry {
  id: string;
  user_id?: string | null;
  actor_email?: string | null;
  actor_name?: string | null;
  actor_role?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  entity_label?: string | null;
  outcome: 'SUCCESS' | 'FAILURE' | string;
  request_id?: string | null;
  old_values?: Record<string, any> | null;
  new_values?: Record<string, any> | null;
  ip_address?: string | null;
  user_agent?: string | null;
  reason?: string | null;
  prev_hash?: string | null;
  entry_hash?: string | null;
  created_at: string;
}

export interface AuditSummary {
  total_actions: number;
  total_deleted_users: number;
  total_deleted_records: number;
  total_suspended_users: number;
  total_failed_actions: number;
  recoverable_deleted_records: number;
}

export interface AuditVerifyResult {
  valid: boolean;
  checked_entries: number;
  verified_entries: number;
  broken_at_id?: string | null;
  reason?: string | null;
}

export interface AdminRecordItem {
  id: string;
  entity_type: string;
  label: string;
  status: string;
  owner_user_id?: string | null;
  summary: string;
  created_at?: string | null;
}

export interface DeletedRecordItem {
  id: string;
  entity_type: string;
  entity_id: string;
  entity_label: string;
  owner_user_id?: string | null;
  storage_mode: string;
  has_file: boolean;
  reason: string;
  deleted_by_email?: string | null;
  deleted_at?: string | null;
  is_restored: boolean;
  restored_at?: string | null;
  restored_by_email?: string | null;
}

export interface AdminUserDetails {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone?: string | null;
  role: string;
  status: string;
  email_verified: boolean;
  phone_verified: boolean;
  token_version: number;
  last_login?: string | null;
  deleted_at?: string | null;
  created_at?: string | null;
  activity_counts: Record<string, number>;
  recent_audit_events: Array<{
    id: string;
    action: string;
    resource_type: string;
    outcome: string;
    reason?: string | null;
    actor_email?: string | null;
    created_at?: string | null;
  }>;
}

export const SUPPORTED_ENTITY_TYPES = [
  { value: 'lost_report', label: 'Lost Reports' },
  { value: 'found_report', label: 'Found Reports' },
  { value: 'claim', label: 'Claims' },
  { value: 'verification_question', label: 'Verification Questions' },
  { value: 'verification_answer', label: 'Verification Answers' },
  { value: 'claim_appeal', label: 'Claim Appeals' },
  { value: 'dispute', label: 'Disputes' },
  { value: 'claim_evidence', label: 'Claim Evidence' },
  { value: 'report_photograph', label: 'Report Photographs' },
  { value: 'notification', label: 'Notifications' },
  { value: 'support_ticket', label: 'Support Tickets' },
  { value: 'organization', label: 'Organizations' },
] as const;

export const adminService = {
  async getStats() {
    const res = await api.get('/admin/stats');
    return res.data;
  },

  async getUsers(params?: { role?: string; status?: string; skip?: number; limit?: number }) {
    const res = await api.get('/admin/users', { params });
    return res.data;
  },

  async searchUsers(params?: {
    search?: string;
    role?: string;
    status?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResult<any>> {
    const res = await api.get('/admin/users/search', { params });
    return res.data;
  },

  async getUserDetails(userId: string): Promise<AdminUserDetails> {
    const res = await api.get(`/admin/users/${userId}/details`);
    return res.data;
  },

  async suspendUser(userId: string, reason: string) {
    const res = await api.post(`/admin/users/${userId}/suspend`, { reason });
    return res.data;
  },

  async unsuspendUser(userId: string, reason: string) {
    const res = await api.post(`/admin/users/${userId}/unsuspend`, { reason });
    return res.data;
  },

  async restoreUser(userId: string, reason: string) {
    const res = await api.post(`/admin/users/${userId}/restore`, { reason });
    return res.data;
  },

  async deleteUser(
    userId: string,
    params: { reason: string; permanent?: boolean; confirm_super_admin_delete?: boolean }
  ) {
    const res = await api.delete(`/admin/users/${userId}`, { params });
    return res.data;
  },

  async updateUser(userId: string, data: AdminUserUpdate) {
    const res = await api.put(`/admin/users/${userId}`, data);
    return res.data;
  },

  async getOfficers() {
    const res = await api.get('/admin/officers');
    return res.data;
  },

  async createOfficer(data: OfficerCreatePayload) {
    const res = await api.post('/admin/officers', data);
    return res.data;
  },

  async updateOfficer(officerId: string, data: OfficerUpdatePayload) {
    const res = await api.put(`/admin/officers/${officerId}`, data);
    return res.data;
  },

  async getReports(params?: { type?: string; status?: string; limit?: number }) {
    const res = await api.get('/admin/reports', { params });
    return res.data;
  },

  async updateReportStatus(reportId: string, status: string, reason?: string) {
    const res = await api.put(`/admin/reports/${reportId}/status`, { status, reason });
    return res.data;
  },

  async getClaims(params?: { page?: number; page_size?: number; all?: boolean }) {
    const res = await api.get('/claims', { params: { ...params, all: true } });
    return res.data;
  },

  async listRecords(
    entityType: string,
    params?: { search?: string; page?: number; page_size?: number }
  ): Promise<PaginatedResult<AdminRecordItem>> {
    const res = await api.get(`/admin/records/${entityType}`, { params });
    return res.data;
  },

  async deleteRecord(
    entityType: string,
    recordId: string,
    params: { reason: string; permanent?: boolean; force?: boolean }
  ) {
    const res = await api.delete(`/admin/records/${entityType}/${recordId}`, { params });
    return res.data;
  },

  async bulkDeleteRecords(
    entityType: string,
    payload: {
      record_ids: string[];
      reason: string;
      permanent?: boolean;
      force?: boolean;
      confirm: boolean;
    }
  ) {
    const res = await api.post(`/admin/records/${entityType}/bulk-delete`, payload);
    return res.data;
  },

  async listDeletedRecords(params?: {
    entity_type?: string;
    include_restored?: boolean;
    search?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResult<DeletedRecordItem>> {
    const res = await api.get('/admin/deleted-records', { params });
    return res.data;
  },

  async restoreDeletedRecord(deletedId: string, reason: string = 'Restored by Super Admin') {
    const res = await api.post(`/admin/deleted-records/${deletedId}/restore`, { reason });
    return res.data;
  },

  async purgeDeletedRecord(deletedId: string, reason: string, confirmPermanent: boolean) {
    const res = await api.delete(`/admin/deleted-records/${deletedId}`, {
      params: { reason, confirm_permanent: confirmPermanent },
    });
    return res.data;
  },

  async getAuditLogs(limit: number = 50) {
    const res = await api.get('/admin/audit-logs', { params: { limit } });
    return res.data;
  },

  async getAuditSummary(): Promise<AuditSummary> {
    const res = await api.get('/admin/audit-logs/summary');
    return res.data;
  },

  async searchAuditLogs(params?: {
    search?: string;
    action?: string;
    entity_type?: string;
    outcome?: string;
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
  }): Promise<PaginatedResult<AuditLogEntry>> {
    const res = await api.get('/admin/audit-logs/search', { params });
    return res.data;
  },

  async getAuditLogDetail(logId: string): Promise<AuditLogEntry> {
    const res = await api.get(`/admin/audit-logs/${logId}`);
    return res.data;
  },

  async verifyAuditLogs(): Promise<AuditVerifyResult> {
    const res = await api.get('/admin/audit-logs/verify');
    return res.data;
  },

  async exportAuditLogsCsv(params?: {
    search?: string;
    action?: string;
    entity_type?: string;
    outcome?: string;
    date_from?: string;
    date_to?: string;
    limit?: number;
  }): Promise<string> {
    const res = await api.get('/admin/audit-logs/export', {
      params,
      responseType: 'text',
    });
    return res.data;
  },

  async getSettings() {
    const res = await api.get('/admin/settings');
    return res.data;
  },

  async updateSettings(data: PlatformSettingsPayload) {
    const res = await api.post('/admin/settings', data);
    return res.data;
  },

  async getOrganizations(status?: string) {
    const res = await api.get('/admin/organizations', { params: { status } });
    return res.data;
  },

  async createOrganization(data: any) {
    const res = await api.post('/admin/organizations', data);
    return res.data;
  },

  async updateOrganization(orgId: string, data: any) {
    const res = await api.put(`/admin/organizations/${orgId}`, data);
    return res.data;
  },
};
