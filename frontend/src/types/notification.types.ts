export type NotificationType =
  | 'match_found'
  | 'claim_received'
  | 'claim_approved'
  | 'claim_rejected'
  | 'report_update'
  | 'message_received'
  | 'reward_received'
  | 'system_announcement'
  | 'officer_assigned'
  | 'verification_required';

export interface Notification {
  id: string;
  user_id: string;
  type: NotificationType;
  title: string;
  message: string;
  data: Record<string, unknown>;
  is_read: boolean;
  action_url: string | null;
  created_at: string;
}

export interface NotificationFilters {
  is_read?: boolean;
  type?: NotificationType;
  page?: number;
  limit?: number;
}

export interface NotificationPreferences {
  email_notifications: boolean;
  push_notifications: boolean;
  sms_notifications: boolean;
  match_alerts: boolean;
  claim_updates: boolean;
  message_alerts: boolean;
  system_announcements: boolean;
}
