import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { AppRoutes } from './AppRoutes';

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('AppRoutes', () => {
  it('renders dashboard on root route', () => {
    renderAt('/');
    expect(screen.getByText('Backend API Status')).toBeInTheDocument();
    expect(screen.getByText('FEFO Ready')).toBeInTheDocument();
  });

  it('renders domain route for medicines', () => {
    renderAt('/medicines');
    expect(screen.getByText('Medicines Catalog')).toBeInTheDocument();
  });

  it('renders 404 page for unknown paths', () => {
    renderAt('/non-existent-route');
    expect(screen.getByText('Page Not Found')).toBeInTheDocument();
  });
});
