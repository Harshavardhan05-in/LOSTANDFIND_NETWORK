import { api } from './api';
import { Claim, PaginatedResponse } from '@/types';

export const claimService = {
  createClaim: async (data: any): Promise<Claim> => {
    const response = await api.post<Claim>('/claims/', data);
    return response.data;
  },

  getClaims: async (params?: { page?: number; page_size?: number }): Promise<PaginatedResponse<Claim>> => {
    const response = await api.get<PaginatedResponse<Claim>>('/claims/', { params });
    return response.data;
  },

  getClaimById: async (id: string): Promise<Claim> => {
    const response = await api.get<Claim>(`/claims/${id}`);
    return response.data;
  },
};
