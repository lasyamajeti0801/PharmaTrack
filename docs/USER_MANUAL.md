# PharmaTrack Enterprise User Manual

PharmaTrack implements Role-Based Access Control (RBAC) across **8 distinct operational roles**, ensuring least-privilege separation across clinical inventory, warehousing, procurement, distribution, finance, quality assurance, and auditing.

## Role Responsibilities & Workflows

1. **Super Admin (`super_admin`)**
   - Full platform access across all dashboards, RBAC user provisioning (`/admin/users`), account activation/suspension toggles, and audit trail inspection (`/admin/audit-logs`).

2. **Pharmacist (`pharmacist`)**
   - Manages medicine catalog (`/medicines`), dosages, manufacturers, barcode/QR label generation & scanning, inventory monitoring (`/inventory`), FEFO batch selection (`/batches`), purchase requisitions (`/procurement`), and B2B pharmacy sales orders (`/orders`).

3. **Warehouse Manager (`warehouse_manager`)**
   - Registers storage facilities and zones (`/warehouses`), processes stock entries, removals, inter-warehouse transfers, cycle-count adjustments (`/inventory`), receives vendor Goods Receipts against approved Purchase Orders (`/procurement`), and logs cold-chain temperatures (`/quality`).

4. **Supplier (`supplier`)**
   - Views approved supplier offerings (`/suppliers`), monitors dispatched purchase orders (`/procurement`), and reviews settlement status (`/billing`).

5. **Distributor (`distributor`)**
   - Manages fleet carrier assignments (`/shipments`), enforces cold-chain certification on refrigerated orders, updates transit milestones (`packed` -> `in_transit` -> `delivered`), and captures cryptographic SHA-256 Proof of Delivery (`/shipments`).

6. **Finance Manager (`finance_manager`)**
   - Approves high-value Purchase Orders (`>$5,000`), generates customer invoices with configurable tax and discount rules (`/billing`), downloads PDF invoices, records partial/full payment settlements, tracks 30/60/90+ AR aging and supplier payables, and analyzes cashflow (`/reports`).

7. **Quality Control Officer (`qc_officer`)**
   - Monitors cold-chain temperature telemetry and excursion alerts (`/quality`), quarantines expired or suspect batches (`/batches`), initiates Class I/II/III medicine recalls, and documents damaged-stock disposal reports.

8. **Auditor (`auditor`)**
   - Enforces immutable compliance oversight with cross-module read-only access (blocked from mutating POST/PUT/PATCH/DELETE endpoints) plus full authentication & administrative audit log review (`/admin/audit-logs`).

## Operational Tips
- **Global Search:** Use the top-header search bar (`Search SKUs, batches, orders...`) to jump directly to authorized records across modules.
- **Notification Center:** Click the bell icon in the header to view role-targeted alerts (low stock, expiry thresholds, cold-chain excursions) and acknowledge items individually or in bulk.
- **Dark Mode & Accessibility:** Toggle dark/light theme from the header moon/sun icon; full keyboard navigation, skip links (`#main-content`), and `Escape` modal dismissal are supported.
