import { api } from './api';

export const notificationService = {
  async list(page: number = 1, pageSize: number = 20, isRead?: boolean) {
    const res = await api.get('/notifications/', {
      params: { page, page_size: pageSize, is_read: isRead },
    });
    return res.data;
  },

  async markRead(notificationId: string) {
    const res = await api.patch(`/notifications/${notificationId}/read`);
    return res.data;
  },

  async markAllRead() {
    const res = await api.post('/notifications/mark-all-read');
    return res.data;
  },
};
