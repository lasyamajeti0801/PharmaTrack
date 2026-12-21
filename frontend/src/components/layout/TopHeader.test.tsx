import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AuthProvider } from '@/contexts/AuthContext';
import { ThemeProvider } from '@/contexts/ThemeContext';
import { tokenStorage } from '@/lib/apiClient';
import { notificationsService } from '@/services/notificationsService';

import { TopHeader } from './TopHeader';

afterEach(() => {
  vi.restoreAllMocks();
  tokenStorage.clear();
  localStorage.clear();
});

describe('TopHeader Notification Center', () => {
  it('shows unread alert count and allows marking notifications read when authenticated', async () => {
    localStorage.setItem(
      'pharmatrack_auth_user',
      JSON.stringify({
        id: 'u-1',
        email: 'admin@pharmatrack.test',
        full_name: 'Admin User',
        role: 'super_admin',
      }),
    );
    tokenStorage.setTokens('fake-token', 'fake-refresh');

    vi.spyOn(notificationsService, 'getUnreadCount').mockResolvedValue({
      unread_count: 1,
      critical_unread: 1,
    });
    vi.spyOn(notificationsService, 'list').mockResolvedValue({
      count: 1,
      total_pages: 1,
      current_page: 1,
      page_size: 20,
      next: null,
      previous: null,
      results: [
        {
          id: 'n-1',
          recipient: null,
          target_role: 'warehouse_manager',
          category: 'cold_chain',
          severity: 'critical',
          title: 'Cold-Chain Excursion',
          message: 'Freezer bay exceeded 8.00C threshold.',
          reference_key: 'cold-1',
          is_read: false,
          created_at: '2026-12-21T10:00:00Z',
        },
      ],
    });
    const markAllSpy = vi
      .spyOn(notificationsService, 'markAllRead')
      .mockResolvedValue({ updated_count: 1 });

    render(
      <AuthProvider>
        <ThemeProvider>
          <MemoryRouter>
            <TopHeader
              sidebarCollapsed={false}
              onToggleSidebarCollapse={vi.fn()}
              onOpenMobileMenu={vi.fn()}
            />
          </MemoryRouter>
        </ThemeProvider>
      </AuthProvider>,
    );

    const bellButton = screen.getByRole('button', { name: /notifications/i });
    fireEvent.click(bellButton);

    await waitFor(() => {
      expect(screen.getByText('Cold-Chain Excursion')).toBeInTheDocument();
      expect(screen.getByText('Freezer bay exceeded 8.00C threshold.')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /mark all read/i }));
    await waitFor(() => {
      expect(markAllSpy).toHaveBeenCalledTimes(1);
    });
  });
});
