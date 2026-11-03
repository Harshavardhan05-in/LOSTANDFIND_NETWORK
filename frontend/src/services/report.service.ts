import { api } from './api';
import { PaginatedResponse, Report, ReportFilterParams } from '@/types';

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
};
