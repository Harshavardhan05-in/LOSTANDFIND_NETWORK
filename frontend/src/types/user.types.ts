import { UserRole } from './auth.types';

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone?: string | null;
  role: UserRole;
  status: string;
  email_verified: boolean;
  phone_verified: boolean;
  avatar_url?: string | null;
  must_change_password: boolean;
  created_at: string;
  profile?: UserProfile | null;
  officer_profile?: SecurityOfficerProfile | null;
}

export interface UserProfile {
  id: string;
  bio?: string | null;
  address?: string | null;
  state?: string | null;
  district?: string | null;
  city?: string | null;
  trust_score: number;
  total_recoveries: number;
}

export interface SecurityOfficerProfile {
  id: string;
  badge_number: string;
  organization_id?: string | null;
  is_available: boolean;
  working_hours_start?: string | null;
  working_hours_end?: string | null;
  max_active_cases: number;
  current_active_cases: number;
  is_verified: boolean;
}

export interface UserUpdateRequest {
  first_name?: string;
  last_name?: string;
  phone?: string;
  avatar_url?: string;
  bio?: string;
  address?: string;
  state?: string;
  district?: string;
  city?: string;
}
