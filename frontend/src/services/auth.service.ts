import { api } from './api';
import {
  ChangePasswordPayload,
  ForgotPasswordPayload,
  LoginPayload,
  LoginResponse,
  RefreshTokenPayload,
  RegisterPayload,
  ResetPasswordPayload,
  User,
  VerifyEmailPayload,
  VerifyOtpPayload,
} from '@/types';

export const authService = {
  login: async (payload: LoginPayload): Promise<LoginResponse> => {
    const response = await api.post<LoginResponse>('/auth/login', payload);
    return response.data;
  },

  refreshToken: async (payload: RefreshTokenPayload): Promise<LoginResponse> => {
    const response = await api.post<LoginResponse>('/auth/refresh', payload);
    return response.data;
  },

  register: async (payload: RegisterPayload): Promise<User> => {
    const response = await api.post<User>('/auth/register', payload);
    return response.data;
  },

  logout: async (accessToken?: string): Promise<void> => {
    await api.post(
      '/auth/logout',
      undefined,
      accessToken
        ? { headers: { Authorization: `Bearer ${accessToken}` } }
        : undefined
    );
  },

  getCurrentUser: async (): Promise<User> => {
    const response = await api.get<User>('/users/me');
    return response.data;
  },

  verifyEmail: async (payload: VerifyEmailPayload): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>('/auth/verify-email', payload);
    return response.data;
  },

  verifyOtp: async (payload: VerifyOtpPayload): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>('/auth/verify-phone', payload);
    return response.data;
  },

  forgotPassword: async (payload: ForgotPasswordPayload): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>('/auth/forgot-password', payload);
    return response.data;
  },

  resetPassword: async (payload: ResetPasswordPayload): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>('/auth/reset-password', payload);
    return response.data;
  },

  changePassword: async (payload: ChangePasswordPayload): Promise<{ message: string }> => {
    const response = await api.post<{ message: string }>('/auth/change-password', payload);
    return response.data;
  },
};
