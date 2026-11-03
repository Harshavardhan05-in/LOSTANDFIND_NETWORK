import { api } from './api';
import { Match, PaginatedResponse } from '@/types';

export const matchService = {
  getMatches: async (params?: { report_id?: string; page?: number; page_size?: number }): Promise<PaginatedResponse<Match>> => {
    const response = await api.get<PaginatedResponse<Match>>('/matches/', { params });
    return response.data;
  },

  dismissMatch: async (matchId: string): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>(`/matches/${matchId}/dismiss`);
    return response.data;
  },
};
