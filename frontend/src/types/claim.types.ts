export type ClaimStatus =
  | 'submitted'
  | 'under_review'
  | 'verification_pending'
  | 'approved'
  | 'rejected'
  | 'completed'
  | 'cancelled';

export interface Claim {
  id: string;
  report_id: string;
  report_title: string;
  report_image: string | null;
  claimant_id: string;
  claimant_name: string;
  claimant_avatar: string | null;
  status: ClaimStatus;
  description: string;
  proof_of_ownership: string[];
  verification_questions: VerificationQuestion[];
  officer_notes: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface VerificationQuestion {
  question: string;
  answer: string;
  is_correct: boolean | null;
}

export interface CreateClaimRequest {
  report_id: string;
  description: string;
  proof_of_ownership: string[];
  verification_answers: { question: string; answer: string }[];
}

export interface ReviewClaimRequest {
  status: 'approved' | 'rejected';
  officer_notes: string;
  verification_results: { question: string; is_correct: boolean }[];
}

export interface ClaimFilters {
  status?: ClaimStatus;
  report_id?: string;
  sort_by?: 'created_at' | 'status';
  sort_order?: 'asc' | 'desc';
  page?: number;
  limit?: number;
}
