import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from '@/stores/authStore';
import { API_BASE_URL } from '@/lib/constants';

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
});

// Request interceptor to attach bearer token
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = useAuthStore.getState().token;
    if (token && !config.headers?.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor to handle 401 unauthorized with single-flight refresh retry
let refreshPromise: Promise<string | null> | null = null;

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    const reqUrl = originalRequest?.url || '';
    const isAuthEndpoint =
      reqUrl.includes('/auth/login') ||
      reqUrl.includes('/auth/refresh') ||
      reqUrl.includes('/auth/logout');

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry && !isAuthEndpoint) {
      const { refreshToken } = useAuthStore.getState();
      if (refreshToken) {
        originalRequest._retry = true;
        try {
          if (!refreshPromise) {
            refreshPromise = axios
              .post<{ access_token: string; refresh_token?: string }>(
                `${API_BASE_URL}/auth/refresh`,
                { refresh_token: refreshToken },
                { timeout: 15000 }
              )
              .then((res) => {
                const nextAccess = res.data?.access_token;
                const nextRefresh = res.data?.refresh_token || refreshToken;
                if (nextAccess) {
                  useAuthStore.setState({
                    token: nextAccess,
                    refreshToken: nextRefresh,
                    isAuthenticated: true,
                  });
                  return nextAccess;
                }
                return null;
              })
              .catch(() => null)
              .finally(() => {
                refreshPromise = null;
              });
          }

          const newToken = await refreshPromise;
          if (newToken) {
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            return api(originalRequest);
          }
        } catch {
          // fall through to logout
        }
      }
      useAuthStore.getState().logout({ skipRemote: true });
    } else if (error.response?.status === 401 && !isAuthEndpoint) {
      useAuthStore.getState().logout({ skipRemote: true });
    }
    return Promise.reject(error);
  }
);
