import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Boxes, ClipboardList, Search, ShieldAlert } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { batchesService, type MedicineBatch } from '@/services/batchesService';

const STATUS_VARIANTS: Record<
  MedicineBatch['status'],
  'success' | 'warning' | 'danger' | 'secondary'
> = {
  active: 'success',
  quarantined: 'warning',
  expired: 'danger',
  recalled: 'danger',
  depleted: 'secondary',
};

export function BatchesPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [activeTab, setActiveTab] = useState<'batches' | 'recalls' | 'damaged'>('batches');
  const [bannerMessage, setBannerMessage] = useState('');

  const expiringQuery = useQuery({
    queryKey: ['batches-expiring-summary'],
    queryFn: () => batchesService.getExpiringSummary(60),
    retry: false,
  });

  const batchesQuery = useQuery({
    queryKey: ['batches-list', search, statusFilter],
    queryFn: () =>
      batchesService.listBatches({
        search: search || undefined,
        status: statusFilter || undefined,
      }),
    retry: false,
  });

  const recallsQuery = useQuery({
    queryKey: ['recalls-list'],
    queryFn: () => batchesService.listRecalls(),
    retry: false,
    enabled: activeTab === 'recalls',
  });

  const damagedQuery = useQuery({
    queryKey: ['damaged-stock-list'],
    queryFn: () => batchesService.listDamagedStock(),
    retry: false,
    enabled: activeTab === 'damaged',
  });

  const quarantineMutation = useMutation({
    mutationFn: (id: string) => batchesService.quarantineBatch(id, 'Manual dashboard quarantine'),
    onSuccess: (updated) => {
      setBannerMessage(`Batch ${updated.batch_number} quarantined.`);
      queryClient.invalidateQueries({ queryKey: ['batches-list'] });
      queryClient.invalidateQueries({ queryKey: ['batches-expiring-summary'] });
    },
  });

  const sweepMutation = useMutation({
    mutationFn: () => batchesService.quarantineExpired(),
    onSuccess: (res) => {
      setBannerMessage(`Quarantined ${res.quarantined_count} expired batch(es).`);
      queryClient.invalidateQueries({ queryKey: ['batches-list'] });
      queryClient.invalidateQueries({ queryKey: ['batches-expiring-summary'] });
    },
  });

  const summary = expiringQuery.data?.summary;
  const batches = batchesQuery.data?.results ?? [];
  const recalls = recallsQuery.data?.results ?? [];
  const damaged = damagedQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Expiring in 30 Days</CardDescription>
            <CardTitle className="text-2xl text-amber-600">
              {summary?.within_30_days ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Expiring in 60 Days</CardDescription>
            <CardTitle className="text-2xl text-teal">{summary?.within_60_days ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Expiring in 90 Days</CardDescription>
            <CardTitle className="text-2xl">{summary?.within_90_days ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Expired / At-Risk Lots</CardDescription>
            <CardTitle className="text-2xl text-red-600">{summary?.expired_count ?? 0}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      {bannerMessage && (
        <div
          role="status"
          className="rounded-md border border-teal/30 bg-teal/10 px-4 py-2 text-sm text-teal"
        >
          {bannerMessage}
        </div>
      )}

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-teal" />
              Batch Traceability & Expiry Control
            </CardTitle>
            <CardDescription>
              FEFO lot tracking, shelf-life monitoring, quarantine sweeps, recalls, and damage logs.
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant={activeTab === 'batches' ? 'default' : 'outline'}
              size="sm"
              onClick={() => setActiveTab('batches')}
            >
              Batches
            </Button>
            <Button
              type="button"
              variant={activeTab === 'recalls' ? 'default' : 'outline'}
              size="sm"
              onClick={() => setActiveTab('recalls')}
            >
              Recalls
            </Button>
            <Button
              type="button"
              variant={activeTab === 'damaged' ? 'default' : 'outline'}
              size="sm"
              onClick={() => setActiveTab('damaged')}
            >
              Damaged Stock
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={sweepMutation.isPending}
              onClick={() => sweepMutation.mutate()}
            >
              Quarantine Expired
            </Button>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {activeTab === 'batches' && (
            <>
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="relative flex-1">
                  <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                  <input
                    type="search"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search batch number, SKU, or medicine..."
                    aria-label="Search batches"
                    className="h-9 w-full rounded-md border bg-background pl-8 pr-3 text-sm"
                  />
                </div>
                <select
                  aria-label="Filter by batch status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="h-9 rounded-md border bg-background px-3 text-sm"
                >
                  <option value="">All Statuses</option>
                  <option value="active">Active</option>
                  <option value="quarantined">Quarantined</option>
                  <option value="recalled">Recalled</option>
                  <option value="expired">Expired</option>
                  <option value="depleted">Depleted</option>
                </select>
              </div>

              {batchesQuery.isLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : batchesQuery.isError || batches.length === 0 ? (
                <EmptyState
                  icon={Boxes}
                  title="No Traceable Batches Found"
                  description="Register batches during receiving or adjust your search filters."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b text-xs uppercase text-muted-foreground">
                      <tr>
                        <th className="py-2 pr-4">Batch #</th>
                        <th className="py-2 pr-4">Medicine</th>
                        <th className="py-2 pr-4">Warehouse</th>
                        <th className="py-2 pr-4">Expiry</th>
                        <th className="py-2 pr-4">Shelf Life</th>
                        <th className="py-2 pr-4">Remaining</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {batches.map((batch) => (
                        <tr key={batch.id}>
                          <td className="py-3 pr-4 font-mono text-xs font-semibold">
                            {batch.batch_number}
                          </td>
                          <td className="py-3 pr-4">
                            <p className="font-medium">{batch.medicine_name}</p>
                            <p className="font-mono text-xs text-muted-foreground">
                              {batch.medicine_sku}
                            </p>
                          </td>
                          <td className="py-3 pr-4">{batch.warehouse_code}</td>
                          <td className="py-3 pr-4">
                            <p>{batch.expiry_date}</p>
                            <p className="text-xs text-muted-foreground">
                              {batch.days_until_expiry}d left
                            </p>
                          </td>
                          <td className="py-3 pr-4">{batch.remaining_shelf_life_pct}%</td>
                          <td className="py-3 pr-4 font-semibold">
                            {batch.quantity_remaining} / {batch.initial_quantity}
                          </td>
                          <td className="py-3 pr-4">
                            <Badge variant={STATUS_VARIANTS[batch.status]}>{batch.status}</Badge>
                          </td>
                          <td className="py-3">
                            {batch.status === 'active' && (
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                disabled={quarantineMutation.isPending}
                                onClick={() => quarantineMutation.mutate(batch.id)}
                              >
                                Quarantine
                              </Button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}

          {activeTab === 'recalls' &&
            (recallsQuery.isLoading ? (
              <Skeleton className="h-20 w-full" />
            ) : recalls.length === 0 ? (
              <EmptyState
                icon={ShieldAlert}
                title="No Active Recalls"
                description="No regulatory or quality medicine recalls have been initiated."
              />
            ) : (
              <div className="divide-y">
                {recalls.map((recall) => (
                  <div
                    key={recall.id}
                    className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div>
                      <p className="font-medium">
                        {recall.recall_number} · {recall.medicine_name}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Batches: {recall.affected_batch_numbers.join(', ') || 'All active'} ·{' '}
                        {recall.reason}
                      </p>
                    </div>
                    <Badge variant={recall.status === 'completed' ? 'success' : 'danger'}>
                      {recall.severity.toUpperCase()} · {recall.status}
                    </Badge>
                  </div>
                ))}
              </div>
            ))}

          {activeTab === 'damaged' &&
            (damagedQuery.isLoading ? (
              <Skeleton className="h-20 w-full" />
            ) : damaged.length === 0 ? (
              <EmptyState
                icon={AlertTriangle}
                title="No Damaged Stock Reports"
                description="All inspected lots are currently intact."
              />
            ) : (
              <div className="divide-y">
                {damaged.map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div>
                      <p className="font-medium">
                        {item.report_number} · {item.batch_number} ({item.medicine_name})
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {item.quantity_damaged} units damaged ({item.cause}) in{' '}
                        {item.warehouse_code}
                      </p>
                    </div>
                    <Badge variant={item.disposal_status === 'disposed' ? 'success' : 'warning'}>
                      {item.disposal_status}
                    </Badge>
                  </div>
                ))}
              </div>
            ))}
        </CardContent>
      </Card>
    </div>
  );
}
