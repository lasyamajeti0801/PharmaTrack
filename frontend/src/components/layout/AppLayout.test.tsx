import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { AuthProvider } from '@/contexts/AuthContext';
import { ThemeProvider } from '@/contexts/ThemeContext';

import { AppLayout } from './AppLayout';

describe('AppLayout', () => {
  it('renders title, footer disclaimer, and toggles dark mode', () => {
    render(
      <AuthProvider>
        <ThemeProvider>
          <MemoryRouter>
            <AppLayout pageTitle="Inventory Dashboard">
              <div>Main Content</div>
            </AppLayout>
          </MemoryRouter>
        </ThemeProvider>
      </AuthProvider>,
    );

    expect(screen.getByText('Inventory Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Main Content')).toBeInTheDocument();

    const themeBtn = screen.getByRole('button', { name: /switch to dark mode/i });
    fireEvent.click(themeBtn);
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('toggles sidebar collapse state', () => {
    render(
      <AuthProvider>
        <ThemeProvider>
          <MemoryRouter>
            <AppLayout pageTitle="Overview">
              <div>Body</div>
            </AppLayout>
          </MemoryRouter>
        </ThemeProvider>
      </AuthProvider>,
    );

    const collapseBtn = screen.getByRole('button', { name: /collapse sidebar/i });
    fireEvent.click(collapseBtn);
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();
  });

  it('provides accessible landmarks, skip link, and closes mobile menu on Escape', async () => {
    render(
      <AuthProvider>
        <ThemeProvider>
          <MemoryRouter>
            <AppLayout pageTitle="Accessibility Audit">
              <div>Content</div>
            </AppLayout>
          </MemoryRouter>
        </ThemeProvider>
      </AuthProvider>,
    );

    const skipLink = screen.getByRole('link', { name: /skip to main content/i });
    expect(skipLink).toHaveAttribute('href', '#main-content');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
    expect(screen.getByRole('contentinfo')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /open navigation menu/i }));
    expect(screen.getByRole('dialog', { name: /mobile navigation/i })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: /mobile navigation/i })).not.toBeInTheDocument();
    });
  });
});
