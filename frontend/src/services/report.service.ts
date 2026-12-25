import { api, MULTIPART_UPLOAD_TIMEOUT_MS } from './api';
import { CATEGORY_UUID_MAP } from '@/lib/constants';
import { PaginatedResponse, Report, ReportFilterParams } from '@/types';

export interface CategoryOption {
  id: string;
  name: string;
  slug: string;
  icon?: string | null;
}

export interface VerificationQuestionTemplate {
  key: string;
  category_key: string;
  question_text: string;
  display_order: number;
}

export interface VerificationQuestionItem {
  id: string;
  report_id: string;
  question_text: string;
  display_order: number;
  is_active: boolean;
  source_template_key?: string | null;
}

function extractUploadErrorMessage(err: any): string {
  if (err?.response?.status === 401) {
    return 'Authentication session expired. Please sign in again and retry uploading photographs.';
  }
  if (!err?.response && (err?.code === 'ECONNABORTED' || err?.message)) {
    return err?.code === 'ECONNABORTED'
      ? 'Upload timed out while sending photographs. Please check your connection and retry.'
      : `Network error: ${err.message}`;
  }
  return (
    err?.response?.data?.message ||
    err?.response?.data?.detail ||
    err?.message ||
    'Photograph upload failed.'
  );
}

/**
 * Thrown when report creation succeeds but the subsequent photograph upload fails.
 * Preserves the created report so callers can retry photo upload without recreating the report.
 */
export class PhotoUploadPartialError extends Error {
  readonly report: Report;
  readonly cause: unknown;

  constructor(report: Report, message: string, cause?: unknown) {
    super(message);
    this.name = 'PhotoUploadPartialError';
    this.report = report;
    this.cause = cause;
  }
}

export const reportService = {
  createReport: async (data: any, files?: File[]): Promise<Report> => {
    const response = await api.post<Report>('/reports/', data);
    const createdReport = response.data;

    if (files && files.length > 0) {
      try {
        return await reportService.uploadReportPhotos(createdReport.id, files);
      } catch (uploadErr) {
        const reason = extractUploadErrorMessage(uploadErr);
        throw new PhotoUploadPartialError(
          createdReport,
          `Report saved, but photograph upload failed: ${reason}. Click submit again to retry uploading photos.`,
          uploadErr
        );
      }
    }
    return createdReport;
  },

  uploadReportPhotos: async (reportId: string, files: File[]): Promise<Report> => {
    const formData = new FormData();
    files.forEach((file) => {
      formData.append('files', file);
    });
    try {
      const response = await api.post<Report>(`/reports/${reportId}/photos`, formData, {
        timeout: MULTIPART_UPLOAD_TIMEOUT_MS,
      });
      return response.data;
    } catch (err: any) {
      throw new Error(extractUploadErrorMessage(err), { cause: err });
    }
  },

  deleteReportPhoto: async (reportId: string, photoId: string): Promise<Report> => {
    const response = await api.delete<Report>(`/reports/${reportId}/photos/${photoId}`);
    return response.data;
  },

  getReports: async (params?: ReportFilterParams): Promise<PaginatedResponse<Report>> => {
    const response = await api.get<PaginatedResponse<Report>>('/reports/', { params });
    return response.data;
  },

  getMyReports: async (params?: { page?: number; page_size?: number }): Promise<PaginatedResponse<Report>> => {
    const response = await api.get<PaginatedResponse<Report>>('/reports/my', { params });
    return response.data;
  },

  getReportById: async (id: string): Promise<Report> => {
    const response = await api.get<Report>(`/reports/${id}`);
    return response.data;
  },

  updateReport: async (id: string, data: any): Promise<Report> => {
    const response = await api.patch<Report>(`/reports/${id}`, data);
    return response.data;
  },

  getReportContact: async (id: string): Promise<{ report_id: string; reporter_phone: string | null }> => {
    const response = await api.get<{ report_id: string; reporter_phone: string | null }>(`/reports/${id}/contact`);
    return response.data;
  },

  cancelReport: async (id: string): Promise<{ message: string }> => {
    const response = await api.delete<{ message: string }>(`/reports/${id}`);
    return response.data;
  },

  getCategories: async (): Promise<CategoryOption[]> => {
    const response = await api.get<CategoryOption[]>('/categories');
    return Array.isArray(response.data) ? response.data : [];
  },

  getQuestionTemplates: async (params: {
    category_id?: string;
    subcategory_id?: string;
    category_slug?: string;
  }): Promise<VerificationQuestionTemplate[]> => {
    const response = await api.get<VerificationQuestionTemplate[]>('/categories/question-templates', {
      params,
    });
    return Array.isArray(response.data) ? response.data : [];
  },

  getReportQuestions: async (
    reportId: string,
    includeInactive: boolean = false
  ): Promise<VerificationQuestionItem[]> => {
    const response = await api.get<VerificationQuestionItem[]>(
      `/reports/${reportId}/verification-questions`,
      { params: includeInactive ? { include_inactive: true } : undefined }
    );
    return Array.isArray(response.data) ? response.data : [];
  },

  addReportQuestion: async (
    reportId: string,
    questionText: string,
    displayOrder: number = 100
  ): Promise<VerificationQuestionItem> => {
    const response = await api.post<VerificationQuestionItem>(
      `/reports/${reportId}/verification-questions`,
      { question_text: questionText, display_order: displayOrder }
    );
    return response.data;
  },

  updateReportQuestion: async (
    reportId: string,
    questionId: string,
    payload: { question_text?: string; is_active?: boolean; display_order?: number }
  ): Promise<VerificationQuestionItem> => {
    const response = await api.patch<VerificationQuestionItem>(
      `/reports/${reportId}/verification-questions/${questionId}`,
      payload
    );
    return response.data;
  },

  resolveCategoryUuid: (selectedKey: string, liveCategories: CategoryOption[]): string => {
    const normalized = (selectedKey || '').trim().toLowerCase();
    if (!normalized) {
      throw new Error('Please select an item category.');
    }
    if (liveCategories.length > 0) {
      const exact = liveCategories.find(
        (c) => c.id.toLowerCase() === normalized || c.slug.toLowerCase() === normalized
      );
      if (exact) return exact.id;
      const firstToken = normalized.split('-')[0];
      const partial = liveCategories.find(
        (c) =>
          c.slug.toLowerCase().includes(firstToken) ||
          c.name.toLowerCase().includes(firstToken)
      );
      if (partial) return partial.id;
      throw new Error(`Unknown item category "${selectedKey}". Please select a valid category.`);
    }
    const staticUuid = CATEGORY_UUID_MAP[normalized];
    if (!staticUuid) {
      throw new Error(`Unknown item category "${selectedKey}". Please select a valid category.`);
    }
    return staticUuid;
  },
};
