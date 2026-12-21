import { useQuery } from '@tanstack/react-query';
import { BarChart3, DollarSign, TrendingUp } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { billingService } from '@/services/billingService';

export function ReportsPage() {
  const revenueQuery = useQuery({
    queryKey: ['finance-revenue-analytics'],
    queryFn: () => billingService.getRevenueAnalytics(),
    retry: false,
  });

  const arQuery = useQuery({
    queryKey: ['finance-receivables'],
    queryFn: () => billingService.getReceivables(),
    retry: false,
  });

  const apQuery = useQuery({
    queryKey: ['finance-payables'],
    queryFn: () => billingService.getPayables(),
    retry: false,
  });

  const rev = revenueQuery.data;
  const ar = arQuery.data;
  const ap = apQuery.data;

  const chartData =
    rev?.monthly_trend.map((row) => ({
      month: row.month,
      Billed: Number(row.billed),
      Collected: Number(row.collected),
    })) ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Gross Billed Revenue</CardDescription>
            <CardTitle className="text-2xl">${rev?.gross_billed ?? '0.00'}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Collected Cash</CardDescription>
            <CardTitle className="text-2xl text-teal">
              ${rev?.collected_revenue ?? '0.00'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Open Supplier Payables</CardDescription>
            <CardTitle className="text-2xl text-amber-600">
              ${ap?.total_payable ?? '0.00'}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Collection Efficiency</CardDescription>
            <CardTitle className="text-2xl text-emerald-600">
              {rev?.collection_rate_pct ?? 0}%
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5 text-teal" />
            Monthly Billed vs. Collected Revenue
          </CardTitle>
          <CardDescription>
            Cash conversion trend alongside tax (${rev?.total_tax ?? '0.00'}) and discounts ($
            {rev?.total_discounts ?? '0.00'}).
          </CardDescription>
        </CardHeader>
        <CardContent>
          {revenueQuery.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="month" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Billed" fill="#0F2744" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Collected" fill="#0D9488" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <DollarSign className="h-5 w-5 text-teal" />
              Accounts Receivable Aging
            </CardTitle>
            <CardDescription>Open invoice balances segmented by days past due.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between border-b py-1.5">
              <span>Current (Not Yet Due)</span>
              <span className="font-semibold">${ar?.aging_buckets.current ?? '0.00'}</span>
            </div>
            <div className="flex justify-between border-b py-1.5">
              <span>1–30 Days Overdue</span>
              <span className="font-semibold">${ar?.aging_buckets['1_30_days'] ?? '0.00'}</span>
            </div>
            <div className="flex justify-between border-b py-1.5">
              <span>31–60 Days Overdue</span>
              <span className="font-semibold">${ar?.aging_buckets['31_60_days'] ?? '0.00'}</span>
            </div>
            <div className="flex justify-between py-1.5">
              <span>61+ Days Overdue</span>
              <span className="font-semibold text-red-600">
                ${ar?.aging_buckets['61_plus_days'] ?? '0.00'}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BarChart3 className="h-5 w-5 text-teal" />
              Open Supplier Payables
            </CardTitle>
            <CardDescription>
              Vendor Purchase Order liabilities awaiting settlement.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {ap && ap.payables.length > 0 ? (
              <div className="divide-y text-sm">
                {ap.payables.map((row) => (
                  <div
                    key={row.purchase_order_id}
                    className="flex items-center justify-between py-2"
                  >
                    <div>
                      <p className="font-medium">
                        {row.po_number} · {row.supplier_name}
                      </p>
                      <p className="text-xs text-muted-foreground">Due {row.due_date}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold">${row.balance_due}</span>
                      <Badge variant={row.is_overdue ? 'danger' : 'secondary'}>
                        {row.is_overdue ? 'Overdue' : 'Current'}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">All vendor payables settled.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
