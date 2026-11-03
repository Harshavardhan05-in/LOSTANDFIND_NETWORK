export type MatchStatus = 'pending' | 'confirmed' | 'rejected' | 'expired';

export interface Match {
  id: string;
  lost_report_id: string;
  found_report_id: string;
  lost_report_title: string;
  found_report_title: string;
  lost_report_image: string | null;
  found_report_image: string | null;
  confidence_score: number;
  match_reasons: string[];
  status: MatchStatus;
  confirmed_by: string | null;
  confirmed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface MatchFilters {
  status?: MatchStatus;
  min_confidence?: number;
  sort_by?: 'confidence_score' | 'created_at';
  sort_order?: 'asc' | 'desc';
  page?: number;
  limit?: number;
}
