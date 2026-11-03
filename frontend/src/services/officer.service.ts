import { api } from './api';

export interface DutyUpdatePayload {
  is_available?: boolean;
  badge_number?: string;
  department?: string;
  assigned_district?: string;
}

export interface ClaimReviewPayload {
  status: 'under_review' | 'more_evidence_required' | 'approved' | 'rejected' | 'disputed';
  officer_notes?: string;
  admin_notes?: string;
  rejection_reason?: string;
  is_suspicious?: boolean;
}

export const officerService = {
  async getDashboard() {
    const res = await api.get('/officer/dashboard');
    return res.data;
  },

  async updateDuty(payload: DutyUpdatePayload) {
    const res = await api.post('/officer/duty', payload);
    return res.data;
  },

  async getCases(statusFilter?: string) {
    const res = await api.get('/officer/cases', {
      params: statusFilter && statusFilter !== 'all' ? { status_filter: statusFilter } : undefined,
    });
    return res.data;
  },

  async reviewClaim(claimId: string, payload: ClaimReviewPayload) {
    const res = await api.patch(`/claims/${claimId}/review`, payload);
    return res.data;
  },

  async assignCase(officerId: string, claimId: string, notes?: string) {
    const res = await api.post('/officer/assign', {
      officer_id: officerId,
      claim_id: claimId,
      notes,
    });
    return res.data;
  },
};
