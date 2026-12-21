import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';

import { AppLayout } from '@/components/layout/AppLayout';
import { SidebarNav } from '@/components/layout/SidebarNav';
import { ThemeProvider } from '@/contexts/ThemeContext';
import { AppRoutes } from '@/routes/AppRoutes';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AppLayout
            pageTitle="Supply Chain Control Center"
            sidebar={({ collapsed, onNavigate }) => (
              <SidebarNav collapsed={collapsed} onNavigate={onNavigate} />
            )}
          >
            <AppRoutes />
          </AppLayout>
        </BrowserRouter>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

export default App;
