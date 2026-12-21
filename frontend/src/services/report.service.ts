import { api } from './api';
import { CATEGORY_UUID_MAP } from '@/lib/constants';
import { PaginatedResponse, Report, ReportFilterParams } from '@/types';

export interface CategoryOption {
  id: string;
  name: string;
  slug: string;
  icon?: string | null;
}

export const reportService = {
  createReport: async (data: any): Promise<Report> => {
    const response = await api.post<Report>('/reports/', data);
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

  cancelReport: async (id: string): Promise<{ message: string }> => {
    const response = await api.delete<{ message: string }>(`/reports/${id}`);
    return response.data;
  },

  getCategories: async (): Promise<CategoryOption[]> => {
    const response = await api.get<CategoryOption[]>('/categories');
    return Array.isArray(response.data) ? response.data : [];
  },

  resolveCategoryUuid: (selectedKey: string, liveCategories: CategoryOption[]): string => {
    if (liveCategories.length > 0) {
      const normalized = selectedKey.toLowerCase();
      const firstToken = normalized.split('-')[0];
      const exact = liveCategories.find(
        (c) => c.id === selectedKey || c.slug.toLowerCase() === normalized
      );
      if (exact) return exact.id;
      const partial = liveCategories.find(
        (c) =>
          c.slug.toLowerCase().includes(firstToken) ||
          c.name.toLowerCase().includes(firstToken)
      );
      if (partial) return partial.id;
      return liveCategories[0].id;
    }
    return CATEGORY_UUID_MAP[selectedKey] || '00000000-0000-0000-0000-000000000001';
  },
};
