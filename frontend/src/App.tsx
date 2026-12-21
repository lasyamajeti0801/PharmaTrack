import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { PackageCheck } from 'lucide-react';
import { BrowserRouter } from 'react-router-dom';

import { EmptyState } from '@/components/common/EmptyState';
import { AppLayout } from '@/components/layout/AppLayout';
import { SidebarNav } from '@/components/layout/SidebarNav';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ThemeProvider } from '@/contexts/ThemeContext';

const queryClient = new QueryClient();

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
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Inventory Status</CardDescription>
                <CardTitle className="text-2xl">FEFO Active</CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant="success">Batch Traceability Ready</Badge>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Warehouses</CardDescription>
                <CardTitle className="text-2xl">Multi-Site Network</CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant="secondary">Cold-Chain Monitored</Badge>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Forecasting Engine</CardDescription>
                <CardTitle className="text-2xl">AI Demand Signals</CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant="outline">Chronological Validation</Badge>
              </CardContent>
            </Card>
          </div>

          <EmptyState
            icon={PackageCheck}
            title="PharmaTrack Workspace Ready"
            description="Navigation routes, authentication, and domain modules will populate this workspace across upcoming phases."
          />
          </AppLayout>
        </BrowserRouter>
      </QueryClientProvider>
    </ThemeProvider>
  );
}

export default App;
