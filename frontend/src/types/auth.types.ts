export const UserRole = {
  INDIVIDUAL: 'individual',
  SECURITY_OFFICER: 'security_officer',
  SUPER_ADMIN: 'super_admin',
} as const;

export type UserRole = (typeof UserRole)[keyof typeof UserRole];

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  first_name: string;
  last_name: string;
  email: string;
  phone?: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user_id: string;
  email: string;
  role: UserRole;
  must_change_password: boolean;
  user?: import('./user.types').User;
}

export interface RefreshTokenPayload {
  refresh_token: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface ResetPasswordPayload {
  token: string;
  new_password: string;
}

export interface VerifyEmailPayload {
  token: string;
}

export interface VerifyOtpPayload {
  phone: string;
  otp: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}
