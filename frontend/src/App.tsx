import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';

import { useAuthStore } from '@/stores/authStore';
import { UserRole } from '@/types';
import { ErrorBoundary } from '@/components/ui/ErrorBoundary';
import { ProtectedRoute } from '@/components/common/ProtectedRoute';
import { RoleGuard } from '@/components/common/RoleGuard';

// Layouts
import { PublicLayout } from '@/components/layout/PublicLayout';
import { AppLayout } from '@/components/layout/AppLayout';

// Public Pages
import { HomePage } from '@/pages/public/HomePage';
import { AboutPage } from '@/pages/public/AboutPage';
import { HowItWorksPage } from '@/pages/public/HowItWorksPage';
import { ContactPage } from '@/pages/public/ContactPage';
import { NotFoundPage } from '@/pages/public/NotFoundPage';

// Auth Pages
import { LoginPage } from '@/pages/auth/LoginPage';
import { RegisterPage } from '@/pages/auth/RegisterPage';
import { ForgotPasswordPage } from '@/pages/auth/ForgotPasswordPage';
import { VerifyEmailPage } from '@/pages/auth/VerifyEmailPage';

// User Dashboard Pages
import { DashboardPage } from '@/pages/dashboard/DashboardPage';
import { ReportLostPage } from '@/pages/dashboard/ReportLostPage';
import { ReportFoundPage } from '@/pages/dashboard/ReportFoundPage';
import { DiscoverPage } from '@/pages/dashboard/DiscoverPage';
import { MatchesPage } from '@/pages/dashboard/MatchesPage';
import { MyReportsPage } from '@/pages/dashboard/MyReportsPage';
import { ClaimsPage } from '@/pages/dashboard/ClaimsPage';
import { MessagesPage } from '@/pages/dashboard/MessagesPage';
import { NotificationsPage } from '@/pages/dashboard/NotificationsPage';
import { WalletPage } from '@/pages/dashboard/WalletPage';
import { ProfilePage } from '@/pages/dashboard/ProfilePage';
import { SettingsPage } from '@/pages/dashboard/SettingsPage';

// Officer Pages
import { OfficerDashboardPage } from '@/pages/officer/OfficerDashboardPage';
import { AssignedCasesPage } from '@/pages/officer/AssignedCasesPage';
import { OfficerSettingsPage } from '@/pages/officer/OfficerSettingsPage';

// Admin Pages
import { AdminDashboardPage } from '@/pages/admin/AdminDashboardPage';
import { UserManagementPage } from '@/pages/admin/UserManagementPage';
import { ReportManagementPage } from '@/pages/admin/ReportManagementPage';
import { ClaimManagementPage } from '@/pages/admin/ClaimManagementPage';
import { OfficerManagementPage } from '@/pages/admin/OfficerManagementPage';
import { AIMonitoringPage } from '@/pages/admin/AIMonitoringPage';
import { FinancePage } from '@/pages/admin/FinancePage';
import { AnalyticsPage } from '@/pages/admin/AnalyticsPage';
import { AuditLogPage } from '@/pages/admin/AuditLogPage';
import { PlatformSettingsPage } from '@/pages/admin/PlatformSettingsPage';
import { VerificationManagementPage } from '@/pages/admin/VerificationManagementPage';
import { RecordManagementPage } from '@/pages/admin/RecordManagementPage';
import { DeletedRecordsPage } from '@/pages/admin/DeletedRecordsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60 * 1000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const App: React.FC = () => {
  const { initialize } = useAuthStore();

  useEffect(() => {
    initialize();
  }, [initialize]);

  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            {/* ── Public Website Routes ────────────────────────────── */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/how-it-works" element={<HowItWorksPage />} />
              <Route path="/contact" element={<ContactPage />} />
            </Route>

            {/* ── Auth Routes ──────────────────────────────────────── */}
            <Route path="/discover" element={<Navigate to="/dashboard/discover" replace />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />

            {/* ── Authenticated User Dashboard Routes ──────────────── */}
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="report-lost" element={<ReportLostPage />} />
              <Route path="report-found" element={<ReportFoundPage />} />
              <Route path="discover" element={<DiscoverPage />} />
              <Route path="matches" element={<MatchesPage />} />
              <Route path="my-reports" element={<MyReportsPage />} />
              <Route path="claims" element={<ClaimsPage />} />
              <Route path="messages" element={<MessagesPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="wallet" element={<WalletPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>

            {/* ── Security Officer Routes ──────────────────────────── */}
            <Route
              path="/officer"
              element={
                <ProtectedRoute>
                  <RoleGuard allowedRoles={[UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]}>
                    <AppLayout />
                  </RoleGuard>
                </ProtectedRoute>
              }
            >
              <Route index element={<OfficerDashboardPage />} />
              <Route path="cases" element={<AssignedCasesPage />} />
              <Route path="settings" element={<OfficerSettingsPage />} />
            </Route>

            {/* ── Super Admin Routes ───────────────────────────────── */}
            <Route
              path="/admin"
              element={
                <ProtectedRoute>
                  <RoleGuard allowedRoles={[UserRole.SUPER_ADMIN]}>
                    <AppLayout />
                  </RoleGuard>
                </ProtectedRoute>
              }
            >
              <Route index element={<AdminDashboardPage />} />
              <Route path="users" element={<UserManagementPage />} />
              <Route path="reports" element={<ReportManagementPage />} />
              <Route path="claims" element={<ClaimManagementPage />} />
              <Route path="verification" element={<VerificationManagementPage />} />
              <Route path="records" element={<RecordManagementPage />} />
              <Route path="deleted" element={<DeletedRecordsPage />} />
              <Route path="officers" element={<OfficerManagementPage />} />
              <Route path="ai-monitoring" element={<AIMonitoringPage />} />
              <Route path="finance" element={<FinancePage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="audit-logs" element={<AuditLogPage />} />
              <Route path="settings" element={<PlatformSettingsPage />} />
            </Route>

            {/* ── 404 & Fallback ───────────────────────────────────── */}
            <Route path="/404" element={<NotFoundPage />} />
            <Route path="*" element={<Navigate to="/404" replace />} />
          </Routes>
        </BrowserRouter>
        <Toaster position="top-right" />
      </QueryClientProvider>
    </ErrorBoundary>
  );
};

export default App;
