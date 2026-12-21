export type ReportType = 'lost' | 'found';

export type ReportStatus =
  | 'submitted'
  | 'active'
  | 'recovery_in_progress'
  | 'recovered'
  | 'returned'
  | 'expired'
  | 'cancelled'
  | 'closed';

export type ItemCondition = 'new' | 'good' | 'fair' | 'damaged' | 'unknown';

export interface ReportLocation {
  address: string;
  landmark: string;
  city: string;
  district: string;
  state: string;
  pincode: string;
  latitude: number | null;
  longitude: number | null;
}

export interface Report {
  id: string;
  ticket_number: string;
  report_type: ReportType;
  title: string;
  description: string;
  category: string;
  subcategory: string | null;
  brand: string | null;
  color: string | null;
  item_condition: ItemCondition;
  distinguishing_features: string | null;
  date_lost_found: string;
  time_lost_found: string | null;
  location: ReportLocation;
  images: ReportImage[];
  photographs?: ReportPhotograph[];
  status: ReportStatus;
  reward_amount: number | null;
  reward_type: 'cash' | 'points' | 'none';
  is_urgent: boolean;
  user_id: string;
  user_name: string;
  user_avatar: string | null;
  assigned_officer_id: string | null;
  match_count: number;
  claim_count: number;
  view_count: number;
  ai_description: string | null;
  created_at: string;
  updated_at: string;
  expires_at: string | null;
}

export interface ReportImage {
  id: string;
  url: string;
  thumbnail_url: string;
  is_primary: boolean;
  ai_labels: string[];
}

export interface ReportPhotograph {
  id: string;
  file_path: string;
  file_url: string;
  thumbnail_url?: string | null;
  order: number;
  is_primary: boolean;
  content_type?: string;
  file_size?: number;
}

export interface CreateReportRequest {
  report_type: ReportType;
  title: string;
  description: string;
  category: string;
  subcategory?: string;
  brand?: string;
  color?: string;
  item_condition: ItemCondition;
  distinguishing_features?: string;
  date_lost_found: string;
  time_lost_found?: string;
  location: Omit<ReportLocation, 'latitude' | 'longitude'> & {
    latitude?: number;
    longitude?: number;
  };
  reward_amount?: number;
  reward_type?: 'cash' | 'points' | 'none';
  is_urgent?: boolean;
}

export interface UpdateReportRequest {
  title?: string;
  description?: string;
  status?: ReportStatus;
  reward_amount?: number;
  is_urgent?: boolean;
}

export interface ReportFilters {
  type?: ReportType;
  report_type?: ReportType;
  category?: string;
  status?: ReportStatus;
  state?: string;
  district?: string;
  city?: string;
  date_from?: string;
  date_to?: string;
  search?: string;
  sort_by?: 'created_at' | 'date_lost_found' | 'reward_amount';
  sort_order?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
  limit?: number;
}

export type ReportFilterParams = ReportFilters;
