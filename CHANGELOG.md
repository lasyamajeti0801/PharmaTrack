# Changelog

All notable changes to PharmaTrack will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-21

### Added
- **Phase 1 (001–010):** Django + DRF + PostgreSQL + Redis + Channels backend foundation, React + TypeScript + Vite + Tailwind + Shadcn UI layout, Docker Compose orchestration, and CI runner (`scripts/run_ci.py`).
- **Phase 2 (011–020):** Custom UUID user model, SimpleJWT + token blacklist authentication, activation/password-reset flows, 8-role RBAC permissions, admin user console, audit logging, and API rate limiting/security headers.
- **Phase 3 (021–030):** Medicine catalog models (`MedicineCategory`, `Manufacturer`, `DosageForm`, `Medicine`), search/filtering, EAN/Code128 barcodes & QR generation/scanning, CSV import/export, and `MedicinesPage`.
- **Phase 4 (031–040):** Warehouses, storage zones, transactional stock entries/removals/transfers/adjustments, WebSocket `/ws/inventory/`, low-stock alerts, immutable transaction ledger, `InventoryPage`, and `WarehousesPage`.
- **Phase 5 (041–050):** Batch tracking, manufacturing/expiry validation, configurable expiry alerts, automated quarantine sweep, FEFO batch allocation, recalls, damaged stock reporting, and `BatchesPage`.
- **Phase 6 (051–060):** Suppliers, compliance scoring, purchase requisitions, `$5,000` Finance Manager PO approval gate, goods receipt synchronization, supplier payment tracking, analytics, `SuppliersPage`, and `ProcurementPage`.
- **Phase 7 (061–070):** Pharmacy customers, credit limits, sales order FEFO stock reservations, distributor cold-chain enforcement, shipments, Proof-of-Delivery SHA-256 digests, cancellations/returns, `OrdersPage`, and `ShipmentsPage`.
- **Phase 8 (071–080):** Invoices, configurable tax/discount rules, partial/full payment settlement, AR aging & supplier payables, ReportLab PDF downloads, revenue analytics, `BillingPage`, and `ReportsPage`.
- **Phase 9 (081–090):** Synthetic demand preprocessing, statistical baseline & XGBoost forecasting, chronological evaluation, dynamic reorder/shortage/overstock recommendations, MAD + IsolationForest anomaly detection, cold-chain `TemperatureLog` excursion alerts, `AnalyticsPage`, and `QualityPage`.
- **Phase 10 (091–100):** Role-scoped notifications center, RBAC global search, WCAG accessibility/responsive polish, cross-module integration tests, expanded Vitest & Playwright E2E tests, O(1) query/index optimization & Vite bundle splitting, verified DB backup/recovery CLI, documentation manuals, and production deployment validation.
