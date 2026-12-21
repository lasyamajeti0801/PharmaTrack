import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckSquare, Snowflake, Truck } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { distributionService } from '@/services/distributionService';

export function ShipmentsPage() {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'shipments' | 'distributors'>('shipments');
  const [banner, setBanner] = useState('');

  const shipmentsQuery = useQuery({
    queryKey: ['shipments-list'],
    queryFn: () => distributionService.listShipments(),
    retry: false,
  });

  const distributorsQuery = useQuery({
    queryKey: ['distributors-list'],
    queryFn: () => distributionService.listDistributors(),
    retry: false,
    enabled: tab === 'distributors',
  });

  const podMutation = useMutation({
    mutationFn: (id: string) => distributionService.capturePOD(id, 'Authorized Receiving Officer'),
    onSuccess: () => {
      setBanner('Proof of Delivery captured and shipment marked delivered.');
      queryClient.invalidateQueries({ queryKey: ['shipments-list'] });
      queryClient.invalidateQueries({ queryKey: ['distribution-analytics'] });
    },
  });

  const shipments = shipmentsQuery.data?.results ?? [];
  const distributors = distributorsQuery.data?.results ?? [];

  return (
    <div className="space-y-6">
      {banner && (
        <div
          role="status"
          className="rounded-md border border-teal/30 bg-teal/10 px-4 py-2 text-sm text-teal"
        >
          {banner}
        </div>
      )}

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Truck className="h-5 w-5 text-teal" />
              Shipments, Tracking & Distributors
            </CardTitle>
            <CardDescription>
              Real-time transit milestones, cold-chain fleet compliance, and Proof of Delivery.
            </CardDescription>
          </div>
          <div className="flex gap-2">
            <Button
              type="button"
              size="sm"
              variant={tab === 'shipments' ? 'default' : 'outline'}
              onClick={() => setTab('shipments')}
            >
              Shipments
            </Button>
            <Button
              type="button"
              size="sm"
              variant={tab === 'distributors' ? 'default' : 'outline'}
              onClick={() => setTab('distributors')}
            >
              Distributors
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {tab === 'shipments' ? (
            shipmentsQuery.isLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : shipmentsQuery.isError || shipments.length === 0 ? (
              <EmptyState
                icon={Truck}
                title="No Active Shipments"
                description="Dispatch approved sales orders to monitor transit checkpoints and POD."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b text-xs uppercase text-muted-foreground">
                    <tr>
                      <th className="py-2 pr-4">Shipment #</th>
                      <th className="py-2 pr-4">Order / Customer</th>
                      <th className="py-2 pr-4">Carrier</th>
                      <th className="py-2 pr-4">Handling</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {shipments.map((shp) => (
                      <tr key={shp.id}>
                        <td className="py-3 pr-4 font-mono text-xs font-semibold">
                          {shp.shipment_number}
                        </td>
                        <td className="py-3 pr-4">
                          <p className="font-medium">{shp.customer_name}</p>
                          <p className="font-mono text-xs text-muted-foreground">
                            {shp.order_number} · {shp.warehouse_code}
                          </p>
                        </td>
                        <td className="py-3 pr-4">{shp.carrier_name}</td>
                        <td className="py-3 pr-4">
                          {shp.cold_chain_container ? (
                            <Badge variant="warning">
                              <Snowflake className="mr-1 h-3 w-3" />
                              Cold Chain
                            </Badge>
                          ) : (
                            <Badge variant="secondary">Ambient</Badge>
                          )}
                        </td>
                        <td className="py-3 pr-4">
                          <Badge variant={shp.status === 'delivered' ? 'success' : 'secondary'}>
                            {shp.status}
                          </Badge>
                        </td>
                        <td className="py-3">
                          {shp.status !== 'delivered' && shp.status !== 'cancelled' && (
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => podMutation.mutate(shp.id)}
                            >
                              <CheckSquare className="mr-1 h-3.5 w-3.5" />
                              Capture POD
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          ) : distributorsQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : distributors.length === 0 ? (
            <EmptyState
              icon={Truck}
              title="No Distributors Registered"
              description="Register carrier fleets to manage regional and cold-chain dispatches."
            />
          ) : (
            <div className="divide-y">
              {distributors.map((d) => (
                <div
                  key={d.id}
                  className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <p className="font-medium">
                      {d.name} ({d.code})
                    </p>
                    <p className="text-xs text-muted-foreground">
                      License: {d.license_number} · Region: {d.coverage_region || 'National'} ·
                      Fleet: {d.fleet_size}
                    </p>
                  </div>
                  <Badge variant={d.supports_cold_chain ? 'success' : 'secondary'}>
                    {d.supports_cold_chain ? 'Cold-Chain Certified' : 'Ambient Only'}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
