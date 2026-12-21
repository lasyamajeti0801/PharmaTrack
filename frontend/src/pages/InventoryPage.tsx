import { useQuery } from '@tanstack/react-query';
import { Boxes, Search } from 'lucide-react';
import { useState } from 'react';

import { EmptyState } from '@/components/common/EmptyState';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { inventoryService } from '@/services/inventoryService';

export function InventoryPage() {
  const [search, setSearch] = useState('');

  const summaryQuery = useQuery({
    queryKey: ['inventory-summary'],
    queryFn: () => inventoryService.getInventorySummary(),
    retry: false,
  });

  const inventoryQuery = useQuery({
    queryKey: ['inventory-items', search],
    queryFn: () => inventoryService.listInventory({ search: search || undefined }),
    retry: false,
  });

  const items = inventoryQuery.data?.results ?? [];
  const summary = summaryQuery.data;

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Units On Hand</CardDescription>
            <CardTitle className="text-2xl">
              {summary?.total_on_hand.toLocaleString() ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Available for Dispatch</CardDescription>
            <CardTitle className="text-2xl text-teal">
              {summary?.total_available.toLocaleString() ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Reserved Units</CardDescription>
            <CardTitle className="text-2xl">
              {summary?.total_reserved.toLocaleString() ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Low-Stock Alerts</CardDescription>
            <CardTitle className="text-2xl text-amber-600">
              {summary?.low_stock_count ?? 0}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Boxes className="h-5 w-5 text-teal" />
              Real-Time Inventory
            </CardTitle>
            <CardDescription>
              Live stock balances, reservations, and reorder thresholds across warehouses.
            </CardDescription>
          </div>
          <div className="relative">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search SKU or warehouse..."
              aria-label="Search inventory"
              className="h-9 rounded-md border bg-background pl-8 pr-3 text-sm"
            />
          </div>
        </CardHeader>
        <CardContent>
          {inventoryQuery.isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : inventoryQuery.isError || items.length === 0 ? (
            <EmptyState
              icon={Boxes}
              title="No Inventory Balances Loaded"
              description="Record stock entries or connect to the backend API to monitor live stock levels."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">SKU / Medicine</th>
                    <th className="py-2 pr-4">Warehouse</th>
                    <th className="py-2 pr-4">On Hand</th>
                    <th className="py-2 pr-4">Reserved</th>
                    <th className="py-2 pr-4">Available</th>
                    <th className="py-2">Health</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {items.map((item) => {
                    const isOut = item.quantity_on_hand === 0;
                    const isLow = item.quantity_on_hand <= item.reorder_threshold;
                    return (
                      <tr key={item.id}>
                        <td className="py-3 pr-4">
                          <p className="font-medium">{item.medicine_name}</p>
                          <p className="font-mono text-xs text-muted-foreground">
                            {item.medicine_sku}
                          </p>
                        </td>
                        <td className="py-3 pr-4">
                          {item.warehouse_code}
                          {item.location_code ? ` · ${item.location_code}` : ''}
                        </td>
                        <td className="py-3 pr-4 font-semibold">{item.quantity_on_hand}</td>
                        <td className="py-3 pr-4 text-muted-foreground">
                          {item.reserved_quantity}
                        </td>
                        <td className="py-3 pr-4 font-medium text-teal">
                          {item.available_quantity}
                        </td>
                        <td className="py-3">
                          <Badge variant={isOut ? 'danger' : isLow ? 'warning' : 'success'}>
                            {isOut ? 'Out of Stock' : isLow ? 'Low Stock' : 'Optimal'}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
