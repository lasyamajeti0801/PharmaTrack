import { useQuery } from '@tanstack/react-query';
import { ThermometerSnowflake, Warehouse as WarehouseIcon } from 'lucide-react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { inventoryService } from '@/services/inventoryService';

export function WarehousesPage() {
  const warehousesQuery = useQuery({
    queryKey: ['warehouses'],
    queryFn: () => inventoryService.listWarehouses(),
    retry: false,
  });

  const warehouses = warehousesQuery.data?.results ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <WarehouseIcon className="h-5 w-5 text-teal" />
          Warehouses & Facilities
        </CardTitle>
        <CardDescription>
          Registered pharmaceutical storage hubs, cold-chain capabilities, and zone capacities.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {warehousesQuery.isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : warehousesQuery.isError || warehouses.length === 0 ? (
          <EmptyState
            icon={WarehouseIcon}
            title="No Warehouses Registered"
            description="Connect to the backend API and register warehouses to manage locations and stock."
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {warehouses.map((wh) => (
              <Card key={wh.id} className="border">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs text-muted-foreground">{wh.code}</span>
                    <Badge variant={wh.is_active ? 'success' : 'danger'}>
                      {wh.is_active ? 'Active' : 'Inactive'}
                    </Badge>
                  </div>
                  <CardTitle className="text-base">{wh.name}</CardTitle>
                  <CardDescription>
                    {wh.city}, {wh.country}
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex items-center justify-between text-xs">
                  <span>Capacity: {wh.capacity_units.toLocaleString()} units</span>
                  {wh.supports_cold_chain && (
                    <Badge variant="secondary" className="gap-1">
                      <ThermometerSnowflake className="h-3 w-3" />
                      Cold Chain
                    </Badge>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
