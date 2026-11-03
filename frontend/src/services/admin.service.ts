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

export const adminService = {
  async getStats() {
    const res = await api.get('/admin/stats');
    return res.data;
  },

  async getUsers(params?: { role?: string; status?: string; skip?: number; limit?: number }) {
    const res = await api.get('/admin/users', { params });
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

  async getAuditLogs(limit: number = 50) {
    const res = await api.get('/admin/audit-logs', { params: { limit } });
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
