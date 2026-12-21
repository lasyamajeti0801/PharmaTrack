import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';

import { AppLayout } from '@/components/layout/AppLayout';
import { SidebarNav } from '@/components/layout/SidebarNav';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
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

function ShellRoutes() {
  const { user } = useAuth();
  return (
    <AppLayout
      pageTitle="Supply Chain Control Center"
      sidebar={({ collapsed, onNavigate }) => (
        <SidebarNav
          collapsed={collapsed}
          role={user?.role ?? 'super_admin'}
          onNavigate={onNavigate}
        />
      )}
    >
      <AppRoutes />
    </AppLayout>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <BrowserRouter>
            <ShellRoutes />
          </BrowserRouter>
        </AuthProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

export default App;
