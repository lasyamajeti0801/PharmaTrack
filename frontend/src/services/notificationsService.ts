import { apiClient } from '@/lib/apiClient';
import type { PaginatedResponse } from '@/types/api';

export interface NotificationItem {
  id: string;
  recipient: string | null;
  target_role: string;
  category: string;
  severity: 'info' | 'warning' | 'critical';
  title: string;
  message: string;
  reference_key: string;
  is_read: boolean;
  created_at: string;
}

export interface UnreadCount {
  unread_count: number;
  critical_unread: number;
}

export const notificationsService = {
  async list(params?: Record<string, string | boolean | undefined>) {
    const { data } = await apiClient.get<PaginatedResponse<NotificationItem>>('/notifications/', {
      params,
    });
    return data;
  },

  async getUnreadCount() {
    const { data } = await apiClient.get<{ success: boolean; data: UnreadCount }>(
      '/notifications/unread-count/',
    );
    return data.data;
  },

  async markRead(id: string) {
    const { data } = await apiClient.post<{ success: boolean; data: NotificationItem }>(
      `/notifications/${id}/mark-read/`,
    );
    return data.data;
  },

  async markAllRead() {
    const { data } = await apiClient.post<{
      success: boolean;
      data: { updated_count: number };
    }>('/notifications/mark-all-read/');
    return data.data;
  },
};
