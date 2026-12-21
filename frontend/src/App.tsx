import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Activity, ShieldCheck } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <div className="min-h-screen bg-background p-8 text-foreground">
        <div className="mx-auto max-w-5xl space-y-6">
          <header className="flex flex-wrap items-center justify-between gap-4 border-b pb-6">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy text-white">
                <Activity className="h-5 w-5 text-teal-light" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight">PharmaTrack</h1>
                <p className="text-sm text-muted-foreground">
                  Enterprise Pharmaceutical Inventory & Distribution Platform
                </p>
              </div>
            </div>
            <Badge variant="success" className="gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5" />
              Platform Initialized
            </Badge>
          </header>

          <Card>
            <CardHeader>
              <CardTitle>Supply Chain Control Center</CardTitle>
              <CardDescription>
                React 18 + TypeScript + Vite + Tailwind CSS + Shadcn UI foundation ready.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-md border p-4">
                <p className="text-xs font-medium uppercase text-muted-foreground">Inventory</p>
                <p className="mt-1 text-lg font-semibold">FEFO & Batch Tracking</p>
              </div>
              <div className="rounded-md border p-4">
                <p className="text-xs font-medium uppercase text-muted-foreground">Distribution</p>
                <p className="mt-1 text-lg font-semibold">Multi-Warehouse Network</p>
              </div>
              <div className="rounded-md border p-4">
                <p className="text-xs font-medium uppercase text-muted-foreground">Analytics</p>
                <p className="mt-1 text-lg font-semibold">AI Demand Forecasting</p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </QueryClientProvider>
  );
}

export default App;
