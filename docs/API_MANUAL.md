# PharmaTrack REST API Manual (v1)

- **OpenAPI 3.0 Schema:** `GET /api/v1/schema/`
- **Interactive Swagger UI:** `GET /api/v1/docs/`
- **ReDoc Reference:** `GET /api/v1/redoc/`
- **Total OpenAPI Paths:** 152 (drf-spectacular)

## Authentication & Envelopes

All protected endpoints accept `Authorization: Bearer <access_token>` obtained from `POST /api/v1/auth/login/` or `POST /api/v1/auth/token/`. Refresh tokens rotate and blacklist cleanly via `POST /api/v1/auth/logout/`.

Standardized responses use the project envelope:
- Success: `{"success": true, "message": "...", "data": ...}` (or DRF paginated `{count, total_pages, current_page, page_size, next, previous, results}`)
- Error: `{"success": false, "error": {"code": "...", "message": "..."}}`

## Endpoint Groups by Domain

### Core & System (`apps.core`)
- `GET /api/v1/` — API root discovery
- `GET /api/v1/health/` — Service and database connectivity probe
- `GET /api/v1/search/?q=<query>&limit=5` — Role-scoped global search across medicines, batches, warehouses, suppliers, POs, sales orders, and invoices

### Authentication, Users & Governance (`apps.accounts`)
- `POST /api/v1/auth/register/` & `POST /api/v1/auth/activate/`
- `POST /api/v1/auth/login/`, `POST /api/v1/auth/logout/`, `POST /api/v1/auth/token/`, `POST /api/v1/auth/token/refresh/`, `POST /api/v1/auth/token/verify/`
- `POST /api/v1/auth/password-reset/` & `POST /api/v1/auth/password-reset/confirm/`
- `POST /api/v1/auth/change-password/`
- `GET, PATCH /api/v1/auth/me/` & `GET /api/v1/auth/permissions/`
- `GET, POST /api/v1/users/`, `GET, PUT, PATCH, DELETE /api/v1/users/{id}/`, `POST /api/v1/users/{id}/toggle_active/`
- `GET /api/v1/audit-logs/`, `GET /api/v1/audit-logs/{id}/`

### Pharmaceutical Catalog (`apps.products`)
- CRUD: `/api/v1/categories/`, `/api/v1/manufacturers/`, `/api/v1/dosage-forms/`, `/api/v1/medicines/`
- Catalog actions: `GET /api/v1/medicines/scan/`, `POST /api/v1/medicines/{id}/assign_barcode/`, `GET /api/v1/medicines/{id}/barcode/`, `GET /api/v1/medicines/{id}/qrcode/`, `POST /api/v1/medicines/{id}/deactivate/`, `GET /api/v1/medicines/export_csv/`, `POST /api/v1/medicines/import_csv/`

### Inventory & Warehouses (`apps.inventory`)
- Warehouses & Locations: `/api/v1/warehouses/`, `/api/v1/warehouse-locations/`
- Stock Read & Summaries: `GET /api/v1/inventory/`, `GET /api/v1/inventory/summary/`, `GET /api/v1/inventory/low_stock/`
- Transactional Mutations: `POST /api/v1/inventory/stock-entry/`, `POST /api/v1/inventory/stock-removal/`, `POST /api/v1/inventory/transfer/`, `POST /api/v1/inventory/adjust/`
- Ledger: `GET /api/v1/inventory-transactions/`, `GET /api/v1/inventory-transactions/export_csv/`
- Realtime WebSocket: `/ws/inventory/` (Django Channels)

### Batches, Expiry, Recalls & Quality (`apps.batches`)
- Batches: `/api/v1/batches/`, `GET /api/v1/batches/expiring/`, `POST /api/v1/batches/{id}/quarantine/`, `POST /api/v1/batches/quarantine-expired/`, `POST /api/v1/batches/fefo-allocate/`, `GET /api/v1/batches/{id}/traceability/`
- Alerts, Recalls & Damage: `/api/v1/expiry-alert-configs/`, `/api/v1/recalls/`, `POST /api/v1/recalls/{id}/complete/`, `/api/v1/damaged-stock/`

### Suppliers & Procurement (`apps.procurement`)
- Suppliers: `/api/v1/suppliers/`, `POST /api/v1/suppliers/{id}/approve/`, `POST /api/v1/suppliers/{id}/suspend/`, `GET /api/v1/suppliers/{id}/performance/`, `GET /api/v1/suppliers/analytics/`, `/api/v1/supplier-offerings/`
- Requisitions & POs: `/api/v1/purchase-requisitions/` (`submit`, `approve`, `reject`), `/api/v1/purchase-orders/` (`from-requisition`, `submit`, `approve`, `dispatch`, `cancel`, `report`, `export-csv`)
- Goods Receipt & Vendor Payments: `/api/v1/goods-receipts/`, `/api/v1/supplier-payments/`

### Orders & Distribution (`apps.orders`)
- Customers & Carriers: `/api/v1/customers/`, `/api/v1/distributors/`
- Sales Orders: `/api/v1/sales-orders/` (`submit`, `approve`, `reject`, `reserve`, `release`, `cancel`, `analytics`)
- Shipments, Returns & POD: `/api/v1/shipments/` (`assign-distributor`, `update-status`, `tracking`, `proof-of-delivery`), `/api/v1/proof-of-delivery/`, `/api/v1/returns/`

### Billing & Financial Management (`apps.billing`)
- Invoices: `/api/v1/invoices/` (`from-order`, `apply-tax`, `apply-discount`, `record-payment`, `void`, `flag-overdue`, `download-pdf`, `receivables`, `revenue-analytics`)
- Rules & Settlements: `/api/v1/tax-rules/`, `/api/v1/discounts/`, `/api/v1/payments/`, `GET /api/v1/payables/`, `POST /api/v1/payables/settle/`

### AI Forecasting, Cold-Chain & Notifications (`apps.analytics`, `apps.notifications`)
- ML Forecasting & Risk: `GET /api/v1/analytics/preprocess/`, `GET /api/v1/analytics/baseline-forecast/`, `GET /api/v1/analytics/xgboost-forecast/`, `GET /api/v1/analytics/evaluation/`, `GET /api/v1/analytics/reorder-recommendations/`, `GET /api/v1/analytics/shortage-risk/`, `GET /api/v1/analytics/overstock-risk/`, `GET /api/v1/analytics/anomalies/`
- Cold-Chain Telemetry: `/api/v1/temperature-logs/`, `GET /api/v1/temperature-logs/summary/`
- Notification Center: `/api/v1/notifications/`, `GET /api/v1/notifications/unread-count/`, `POST /api/v1/notifications/{id}/mark-read/`, `POST /api/v1/notifications/mark-all-read/`
