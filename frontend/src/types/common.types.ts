export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface ApiError {
  message: string;
  detail?: string;
  status_code: number;
  errors?: Record<string, string[]>;
}

export interface ApiSuccess<T = null> {
  message: string;
  data: T;
}

export interface SelectOption {
  value: string;
  label: string;
}

export interface FileUploadResponse {
  url: string;
  thumbnail_url: string;
  filename: string;
  size: number;
}

export interface DashboardStats {
  total_lost_reports: number;
  total_found_reports: number;
  total_matches: number;
  total_returns: number;
  active_reports: number;
  pending_claims: number;
  success_rate: number;
}

export interface AdminDashboardStats extends DashboardStats {
  total_users: number;
  total_officers: number;
  total_revenue: number;
  active_users_today: number;
  reports_this_month: number;
  ai_accuracy: number;
}

export interface ChartDataPoint {
  label: string;
  value: number;
}

export interface TimeSeriesDataPoint {
  date: string;
  lost: number;
  found: number;
  matched: number;
}
