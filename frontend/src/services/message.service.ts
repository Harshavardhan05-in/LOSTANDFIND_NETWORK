import { api } from './api';

export const messageService = {
  async listConversations(page: number = 1, pageSize: number = 20) {
    const res = await api.get('/messages/conversations', {
      params: { page, page_size: pageSize },
    });
    return res.data;
  },

  async listMessages(conversationId: string, page: number = 1, pageSize: number = 50) {
    const res = await api.get(`/messages/conversations/${conversationId}/messages`, {
      params: { page, page_size: pageSize },
    });
    return res.data;
  },

  async sendMessage(conversationId: string, content: string, attachments?: string[]) {
    const res = await api.post(`/messages/conversations/${conversationId}/messages`, {
      content,
      attachments,
    });
    return res.data;
  },
};
