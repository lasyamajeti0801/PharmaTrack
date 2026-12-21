import { Route, Routes } from 'react-router-dom';

import { AdminUsersPage } from '@/pages/AdminUsersPage';
import { AuditLogsPage } from '@/pages/AuditLogsPage';
import { BatchesPage } from '@/pages/BatchesPage';
import { BillingPage } from '@/pages/BillingPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { InventoryPage } from '@/pages/InventoryPage';
import { LoginPage } from '@/pages/LoginPage';
import { MedicinesPage } from '@/pages/MedicinesPage';
import { AnalyticsPage } from '@/pages/AnalyticsPage';
import { NotFoundPage } from '@/pages/ModuleWorkspacePage';
import { OrdersPage } from '@/pages/OrdersPage';
import { PasswordResetPage } from '@/pages/PasswordResetPage';
import { ProcurementPage } from '@/pages/ProcurementPage';
import { ProfilePage } from '@/pages/ProfilePage';
import { QualityPage } from '@/pages/QualityPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { ShipmentsPage } from '@/pages/ShipmentsPage';
import { SuppliersPage } from '@/pages/SuppliersPage';
import { WarehousesPage } from '@/pages/WarehousesPage';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<DashboardPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<PasswordResetPage />} />
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/analytics" element={<AnalyticsPage />} />
      <Route path="/medicines" element={<MedicinesPage />} />
      <Route path="/inventory" element={<InventoryPage />} />
      <Route path="/warehouses" element={<WarehousesPage />} />
      <Route path="/batches" element={<BatchesPage />} />
      <Route path="/quality" element={<QualityPage />} />
      <Route path="/suppliers" element={<SuppliersPage />} />
      <Route path="/procurement" element={<ProcurementPage />} />
      <Route path="/orders" element={<OrdersPage />} />
      <Route path="/shipments" element={<ShipmentsPage />} />
      <Route path="/billing" element={<BillingPage />} />
      <Route path="/reports" element={<ReportsPage />} />
      <Route path="/admin/users" element={<AdminUsersPage />} />
      <Route path="/admin/audit-logs" element={<AuditLogsPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
