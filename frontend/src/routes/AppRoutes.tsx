import { Route, Routes } from 'react-router-dom';

import { DashboardPage } from '@/pages/DashboardPage';
import { LoginPage } from '@/pages/LoginPage';
import { ModuleWorkspacePage, NotFoundPage } from '@/pages/ModuleWorkspacePage';
import { PasswordResetPage } from '@/pages/PasswordResetPage';
import { ProfilePage } from '@/pages/ProfilePage';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<DashboardPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<PasswordResetPage />} />
      <Route path="/profile" element={<ProfilePage />} />
      <Route
        path="/analytics"
        element={
          <ModuleWorkspacePage
            title="AI Demand Forecasting"
            description="Chronological demand predictions, shortage alerts, and inventory anomaly detection."
            endpointPath="/api/v1/analytics/"
          />
        }
      />
      <Route
        path="/medicines"
        element={
          <ModuleWorkspacePage
            title="Medicines Catalog"
            description="Pharmaceutical products, categories, manufacturers, dosages, and barcodes."
            endpointPath="/api/v1/medicines/"
          />
        }
      />
      <Route
        path="/inventory"
        element={
          <ModuleWorkspacePage
            title="Real-Time Inventory"
            description="Stock levels, entries, removals, adjustments, and warehouse transfers."
            endpointPath="/api/v1/inventory/"
          />
        }
      />
      <Route
        path="/warehouses"
        element={
          <ModuleWorkspacePage
            title="Warehouses & Locations"
            description="Warehouse registration, zone capacities, and storage bin locations."
            endpointPath="/api/v1/warehouses/"
          />
        }
      />
      <Route
        path="/batches"
        element={
          <ModuleWorkspacePage
            title="Batches & Expiry"
            description="Batch traceability, manufacturing dates, expiry alerts, quarantine, and FEFO."
            endpointPath="/api/v1/batches/"
          />
        }
      />
      <Route
        path="/quality"
        element={
          <ModuleWorkspacePage
            title="Cold Chain & Quality Control"
            description="Temperature telemetry alerts, recalls, and damaged stock inspections."
            endpointPath="/api/v1/quality/"
          />
        }
      />
      <Route
        path="/suppliers"
        element={
          <ModuleWorkspacePage
            title="Suppliers Directory"
            description="Approved pharmaceutical suppliers, ratings, and compliance records."
            endpointPath="/api/v1/suppliers/"
          />
        }
      />
      <Route
        path="/procurement"
        element={
          <ModuleWorkspacePage
            title="Procurement & Purchase Orders"
            description="Purchase requisitions, PO approvals, and goods receipt workflows."
            endpointPath="/api/v1/procurement/"
          />
        }
      />
      <Route
        path="/orders"
        element={
          <ModuleWorkspacePage
            title="Sales Orders & Dispatch"
            description="Pharmacy customer orders, stock reservations, and approvals."
            endpointPath="/api/v1/orders/"
          />
        }
      />
      <Route
        path="/shipments"
        element={
          <ModuleWorkspacePage
            title="Shipments & Delivery"
            description="Distributor assignments, delivery status tracking, and proof-of-delivery."
            endpointPath="/api/v1/shipments/"
          />
        }
      />
      <Route
        path="/billing"
        element={
          <ModuleWorkspacePage
            title="Billing & Invoices"
            description="Automated invoicing, configurable taxes, discounts, and payments."
            endpointPath="/api/v1/billing/"
          />
        }
      />
      <Route
        path="/reports"
        element={
          <ModuleWorkspacePage
            title="Financial Reports"
            description="Revenue analytics, accounts receivable, and supplier payables."
            endpointPath="/api/v1/reports/"
          />
        }
      />
      <Route
        path="/admin/users"
        element={
          <ModuleWorkspacePage
            title="Users & Role Administration"
            description="Account activation, role assignments, and access control policies."
            endpointPath="/api/v1/users/"
          />
        }
      />
      <Route
        path="/admin/audit-logs"
        element={
          <ModuleWorkspacePage
            title="Security & Audit Logs"
            description="Authentication events, permission checks, and supply chain audit trail."
            endpointPath="/api/v1/audit-logs/"
          />
        }
      />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
