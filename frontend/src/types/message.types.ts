export interface Conversation {
  id: string;
  participants: ConversationParticipant[];
  report_id: string | null;
  report_title: string | null;
  last_message: Message | null;
  unread_count: number;
  created_at: string;
  updated_at: string;
}

export interface ConversationParticipant {
  user_id: string;
  user_name: string;
  user_avatar: string | null;
}

export interface Message {
  id: string;
  conversation_id: string;
  sender_id: string;
  sender_name: string;
  sender_avatar: string | null;
  content: string;
  message_type: 'text' | 'image' | 'system';
  is_read: boolean;
  created_at: string;
}

export interface SendMessageRequest {
  conversation_id: string;
  content: string;
  message_type?: 'text' | 'image';
}

export interface CreateConversationRequest {
  participant_id: string;
  report_id?: string;
  initial_message: string;
}
