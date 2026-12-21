import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { User, UserRole } from '@/types';
import { authService } from '@/services/auth.service';

interface AuthState {
  user: User | null;
  token: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;

  // Actions
  login: (email: string, password: string) => Promise<void>;
  register: (data: {
    first_name: string;
    last_name: string;
    email: string;
    phone?: string;
    password: string;
  }) => Promise<void>;
  logout: (options?: { skipRemote?: boolean }) => void;
  initialize: () => Promise<void>;
  setUser: (user: User) => void;
  clearError: () => void;

  // Role helpers
  hasRole: (role: UserRole) => boolean;
  isAdmin: () => boolean;
  isOfficer: () => boolean;
  isUser: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      token: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: true,
      error: null,

      login: async (email: string, password: string) => {
        try {
          set({ isLoading: true, error: null });
          const response = await authService.login({ email, password });
          const fallbackUser: User = response.user || {
            id: response.user_id,
            email: response.email,
            first_name: 'Member',
            last_name: '',
            role: response.role,
            status: 'active',
            email_verified: false,
            phone_verified: false,
            must_change_password: response.must_change_password,
            created_at: new Date().toISOString(),
          };
          set({
            token: response.access_token,
            refreshToken: response.refresh_token,
            user: fallbackUser,
            isAuthenticated: true,
            isLoading: false,
          });
          try {
            const fullUser = await authService.getCurrentUser();
            set({ user: fullUser });
          } catch {
            // Preserve fallback user fields if /users/me is temporarily unavailable
          }
        } catch (error: unknown) {
          const message =
            error instanceof Error ? error.message : 'Login failed';
          set({ error: message, isLoading: false });
          throw error;
        }
      },

      register: async (data) => {
        try {
          set({ isLoading: true, error: null });
          const user = await authService.register(data);
          // auto login after registration
          await get().login(data.email, data.password);
        } catch (error: unknown) {
          const message =
            error instanceof Error ? error.message : 'Registration failed';
          set({ error: message, isLoading: false });
          throw error;
        }
      },

      logout: (options?: { skipRemote?: boolean }) => {
        const currentToken = get().token;
        const skipRemote = Boolean(
          options && typeof options === 'object' && 'skipRemote' in options && options.skipRemote === true
        );
        set({
          user: null,
          token: null,
          refreshToken: null,
          isAuthenticated: false,
          isLoading: false,
          error: null,
        });
        if (!skipRemote && currentToken) {
          authService.logout(currentToken).catch(() => {});
        }
      },

      initialize: async () => {
        const { token } = get();
        if (!token) {
          set({ isLoading: false });
          return;
        }
        try {
          const user = await authService.getCurrentUser();
          set({ user, isAuthenticated: true, isLoading: false });
        } catch {
          get().logout({ skipRemote: true });
          set({ isLoading: false });
        }
      },

      setUser: (user: User) => set({ user }),
      clearError: () => set({ error: null }),

      hasRole: (role: UserRole) => get().user?.role === role,
      isAdmin: () => get().user?.role === UserRole.SUPER_ADMIN,
      isOfficer: () => get().user?.role === UserRole.SECURITY_OFFICER,
      isUser: () => get().user?.role === UserRole.INDIVIDUAL,
    }),
    {
      name: 'findnest-auth',
      partialize: (state) => ({
        token: state.token,
        refreshToken: state.refreshToken,
        user: state.user,
        isAuthenticated: state.isAuthenticated,
      }),
    }
  )
);
