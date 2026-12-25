import { api, MULTIPART_UPLOAD_TIMEOUT_MS } from './api';

export interface ClaimEvidenceItem {
  id: string;
  claim_id: string;
  evidence_type: string;
  file_url?: string | null;
  description?: string | null;
  submitted_at: string;
}

export interface ClaimAnswerItem {
  id: string;
  question_id?: string | null;
  question_text?: string | null;
  answer_text: string;
  is_correct?: boolean | null;
}

export interface ClaimAppealItem {
  id: string;
  claim_id: string;
  appellant_id: string;
  status: 'submitted' | 'under_review' | 'upheld' | 'overturned';
  appeal_reason?: string | null;
  original_status: string;
  original_reviewer_id?: string | null;
  original_rejection_reason?: string | null;
  original_reviewed_at?: string | null;
  assigned_reviewer_id?: string | null;
  decided_by_id?: string | null;
  decision_reason?: string | null;
  decision_notes?: string | null;
  submitted_at: string;
  assigned_at?: string | null;
  decided_at?: string | null;
}

export interface ClaimHistoryEntry {
  id: string;
  action: string;
  label: string;
  actor_label: string;
  actor_id?: string | null;
  old_status?: string | null;
  new_status?: string | null;
  reason?: string | null;
  metadata?: Record<string, any> | null;
  created_at: string;
}

export interface ClaimHistoryPage {
  items: ClaimHistoryEntry[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ClaimReportSummaryItem {
  id: string;
  type: 'lost' | 'found';
  status: string;
  item_name: string;
  brand?: string | null;
  color?: string | null;
  model_name?: string | null;
  description: string;
  state: string;
  district: string;
  city?: string | null;
  area?: string | null;
  landmark?: string | null;
  event_date: string;
  photographs?: Array<{
    id: string;
    file_url: string;
    thumbnail_url?: string | null;
    is_primary: boolean;
  }>;
  private_details?: {
    unique_marks?: string | null;
    hidden_characteristics?: string | null;
    contents_description?: string | null;
    confidential_clues?: string | null;
  } | null;
  reporter_phone?: string | null;
}

export interface ReporterContactDetails {
  claim_id: string;
  report_id: string;
  reporter_name: string;
  reporter_phone: string | null;
  approved_at?: string | null;
}

export interface ClaimRecord {
  id: string;
  lost_report_id: string;
  found_report_id: string;
  claimant_id: string;
  match_id?: string | null;
  status: 'pending' | 'under_review' | 'more_evidence_required' | 'approved' | 'rejected' | 'appealed' | 'disputed' | 'resolved';
  assigned_officer_id?: string | null;
  officer_notes?: string | null;
  admin_notes?: string | null;
  rejection_reason?: string | null;
  is_suspicious: boolean;
  submitted_at: string;
  reviewed_at?: string | null;
  resolved_at?: string | null;
  item_title?: string | null;
  handover_code?: string | null;
  can_appeal?: boolean;
  evidence: ClaimEvidenceItem[];
  answers: ClaimAnswerItem[];
  appeals?: ClaimAppealItem[];
  lost_report?: ClaimReportSummaryItem | null;
  found_report?: ClaimReportSummaryItem | null;
  reporter_contact?: ReporterContactDetails | null;
}

export interface SubmitClaimWithEvidenceInput {
  lost_report_id: string;
  found_report_id: string;
  match_id?: string;
  ownership_clues: string;
  evidence_type?: string;
  answers?: Array<{ question_id: string; answer_text: string }>;
  files?: File[];
}

export interface SubmitAppealInput {
  appeal_reason: string;
  evidence_type?: string;
  files?: File[];
}

export interface SubmitAdditionalEvidenceInput {
  evidence_type: string;
  description: string;
  files?: File[];
}

export interface HandoverRecordItem {
  id: string;
  claim_id: string;
  method: string;
  status: string;
  scheduled_date?: string | null;
  scheduled_time?: string | null;
  location_description?: string | null;
  owner_confirmed: boolean;
  finder_confirmed: boolean;
  completed_at?: string | null;
}

export const ALLOWED_EVIDENCE_MIME_TYPES = new Set([
  'image/jpeg',
  'image/png',
  'image/webp',
  'application/pdf',
]);
export const MAX_EVIDENCE_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_EVIDENCE_FILES_PER_SUBMIT = 5;

export function validateEvidenceFiles(files: File[]): string | null {
  if (files.length > MAX_EVIDENCE_FILES_PER_SUBMIT) {
    return `You can upload at most ${MAX_EVIDENCE_FILES_PER_SUBMIT} proof files at a time.`;
  }
  for (const file of files) {
    const ext = file.name.toLowerCase().split('.').pop() || '';
    const validExt = ['jpg', 'jpeg', 'png', 'webp', 'pdf'].includes(ext);
    if (!ALLOWED_EVIDENCE_MIME_TYPES.has(file.type) && !validExt) {
      return `Unsupported proof format for "${file.name}". Upload JPG, PNG, WEBP, or PDF files.`;
    }
    if (file.size > MAX_EVIDENCE_FILE_BYTES) {
      return `File "${file.name}" exceeds the 5 MB limit.`;
    }
  }
  return null;
}

function normalizeEvidenceEndpointPath(fileUrl: string): string {
  if (fileUrl.startsWith('/api/v1/')) {
    return fileUrl.slice('/api/v1'.length);
  }
  if (fileUrl.startsWith('http://') || fileUrl.startsWith('https://')) {
    try {
      const parsed = new URL(fileUrl);
      if (parsed.pathname.startsWith('/api/v1/')) {
        return `${parsed.pathname.slice('/api/v1'.length)}${parsed.search}`;
      }
      return parsed.pathname;
    } catch {
      return fileUrl;
    }
  }
  return fileUrl;
}

export const claimService = {
  getMyClaims: async (params: { page?: number; page_size?: number } = { page_size: 50 }): Promise<ClaimRecord[]> => {
    const response = await api.get('/claims/my', { params });
    const data = response.data;
    return Array.isArray(data) ? data : Array.isArray(data?.items) ? data.items : [];
  },

  getClaimById: async (claimId: string): Promise<ClaimRecord> => {
    const response = await api.get<ClaimRecord>(`/claims/${claimId}`);
    return response.data;
  },

  submitClaimWithEvidence: async (input: SubmitClaimWithEvidenceInput): Promise<ClaimRecord> => {
    const files = input.files || [];
    const fileErr = validateEvidenceFiles(files);
    if (fileErr) {
      throw new Error(fileErr);
    }

    const formData = new FormData();
    formData.append('lost_report_id', input.lost_report_id);
    formData.append('found_report_id', input.found_report_id);
    if (input.match_id) {
      formData.append('match_id', input.match_id);
    }
    formData.append('ownership_clues', input.ownership_clues);
    formData.append('evidence_type', input.evidence_type || 'ownership_proof');
    if (input.answers && input.answers.length > 0) {
      formData.append('answers_json', JSON.stringify(input.answers));
    }
    files.forEach((file) => {
      formData.append('files', file);
    });

    const response = await api.post<ClaimRecord>('/claims/submit-with-evidence', formData, {
      timeout: MULTIPART_UPLOAD_TIMEOUT_MS,
    });
    return response.data;
  },

  submitAdditionalEvidence: async (
    claimId: string,
    input: SubmitAdditionalEvidenceInput
  ): Promise<ClaimRecord> => {
    const files = input.files || [];
    const fileErr = validateEvidenceFiles(files);
    if (fileErr) {
      throw new Error(fileErr);
    }

    const formData = new FormData();
    formData.append('evidence_type', input.evidence_type || 'supporting_document');
    formData.append('description', input.description);
    files.forEach((file) => {
      formData.append('files', file);
    });

    const response = await api.post<ClaimRecord>(`/claims/${claimId}/evidence`, formData, {
      timeout: MULTIPART_UPLOAD_TIMEOUT_MS,
    });
    return response.data;
  },

  getReporterContact: async (claimId: string): Promise<ReporterContactDetails> => {
    const response = await api.get<ReporterContactDetails>(`/claims/${claimId}/reporter-contact`);
    return response.data;
  },

  fetchPrivateEvidenceBlobUrl: async (
    fileUrl: string
  ): Promise<{ objectUrl: string; contentType: string }> => {
    const endpoint = normalizeEvidenceEndpointPath(fileUrl);
    const response = await api.get<Blob>(endpoint, {
      responseType: 'blob',
    });
    const contentType = String(
      response.headers?.['content-type'] || response.data?.type || 'application/octet-stream'
    );
    const objectUrl = URL.createObjectURL(response.data);
    return { objectUrl, contentType };
  },

  getHandovers: async (): Promise<HandoverRecordItem[]> => {
    const response = await api.get<HandoverRecordItem[]>('/handover/');
    return Array.isArray(response.data) ? response.data : [];
  },

  scheduleHandover: async (payload: {
    claim_id: string;
    method?: string;
    scheduled_date?: string;
    location_description?: string;
  }): Promise<HandoverRecordItem> => {
    const response = await api.post<HandoverRecordItem>('/handover/schedule', {
      method: 'officer_coordinated',
      ...payload,
    });
    return response.data;
  },

  confirmHandover: async (handoverId: string, notes?: string): Promise<any> => {
    const response = await api.post(`/handover/${handoverId}/confirm`, {
      notes: notes || 'Confirmed physical handover completion',
    });
    return response.data;
  },

  submitAppeal: async (claimId: string, input: SubmitAppealInput): Promise<ClaimAppealItem> => {
    const files = input.files || [];
    const fileErr = validateEvidenceFiles(files);
    if (fileErr) {
      throw new Error(fileErr);
    }
    const formData = new FormData();
    formData.append('appeal_reason', input.appeal_reason);
    formData.append('evidence_type', input.evidence_type || 'appeal_evidence');
    files.forEach((file) => {
      formData.append('files', file);
    });
    const response = await api.post<ClaimAppealItem>(`/claims/${claimId}/appeal`, formData, {
      timeout: MULTIPART_UPLOAD_TIMEOUT_MS,
    });
    return response.data;
  },

  getClaimAppeals: async (claimId: string): Promise<ClaimAppealItem[]> => {
    const response = await api.get<ClaimAppealItem[]>(`/claims/${claimId}/appeals`);
    return Array.isArray(response.data) ? response.data : [];
  },

  reassignAppeal: async (
    claimId: string,
    appealId: string,
    payload: { reviewer_id: string; notes?: string }
  ): Promise<ClaimAppealItem> => {
    const response = await api.post<ClaimAppealItem>(
      `/claims/${claimId}/appeals/${appealId}/reassign`,
      payload
    );
    return response.data;
  },

  reviewAppeal: async (
    claimId: string,
    appealId: string,
    payload: { decision: 'upheld' | 'overturned'; decision_reason: string; decision_notes?: string }
  ): Promise<ClaimRecord> => {
    const response = await api.post<ClaimRecord>(
      `/claims/${claimId}/appeals/${appealId}/review`,
      payload
    );
    return response.data;
  },

  getClaimHistory: async (
    claimId: string,
    params: { page?: number; page_size?: number } = { page: 1, page_size: 20 }
  ): Promise<ClaimHistoryPage> => {
    const response = await api.get<ClaimHistoryPage>(`/claims/${claimId}/history`, { params });
    return response.data;
  },
};
