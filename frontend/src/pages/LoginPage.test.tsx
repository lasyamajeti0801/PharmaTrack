import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

import { AuthProvider } from '@/contexts/AuthContext';
import { authService } from '@/services/authService';

import { LoginPage } from './LoginPage';

const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<typeof import('react-router-dom')>('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

describe('LoginPage', () => {
  it('shows validation message when submitting empty fields', async () => {
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/enter both email and password/i);
  });

  it('submits credentials and redirects on success', async () => {
    const loginSpy = vi.spyOn(authService, 'login').mockResolvedValueOnce({
      access: 'acc',
      refresh: 'ref',
      user: {
        id: '1',
        email: 'pharma@pharmatrack.io',
        first_name: 'Maya',
        last_name: 'Lin',
        full_name: 'Maya Lin',
        role: 'pharmacist',
        phone: '',
        department: 'Dispensary',
        is_verified: true,
        is_active: true,
      },
    });

    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <AuthProvider>
          <MemoryRouter>
            <LoginPage />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    );

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'pharma@pharmatrack.io' },
    });
    fireEvent.change(screen.getByLabelText(/^password$/i), {
      target: { value: 'StrongPassword123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith('pharma@pharmatrack.io', 'StrongPassword123!');
      expect(mockNavigate).toHaveBeenCalledWith('/', { replace: true });
    });
  });
});
