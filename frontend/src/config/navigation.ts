import {
  Activity,
  BarChart3,
  Boxes,
  Building2,
  ClipboardCheck,
  FileSpreadsheet,
  LayoutDashboard,
  LucideIcon,
  Package,
  Receipt,
  ShieldAlert,
  ShoppingCart,
  ThermometerSnowflake,
  Truck,
  Users,
  Warehouse,
} from 'lucide-react';

export type UserRole =
  | 'super_admin'
  | 'pharmacist'
  | 'warehouse_manager'
  | 'supplier'
  | 'distributor'
  | 'finance_manager'
  | 'qc_officer'
  | 'auditor';

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  roles: UserRole[];
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

const ALL_ROLES: UserRole[] = [
  'super_admin',
  'pharmacist',
  'warehouse_manager',
  'supplier',
  'distributor',
  'finance_manager',
  'qc_officer',
  'auditor',
];

export const NAVIGATION_SECTIONS: NavSection[] = [
  {
    title: 'Overview',
    items: [
      { label: 'Dashboard', path: '/', icon: LayoutDashboard, roles: ALL_ROLES },
      {
        label: 'AI Forecasting',
        path: '/analytics',
        icon: BarChart3,
        roles: ['super_admin', 'pharmacist', 'warehouse_manager', 'finance_manager', 'auditor'],
      },
    ],
  },
  {
    title: 'Catalog & Inventory',
    items: [
      {
        label: 'Medicines',
        path: '/medicines',
        icon: Package,
        roles: ['super_admin', 'pharmacist', 'warehouse_manager', 'qc_officer', 'auditor'],
      },
      {
        label: 'Inventory',
        path: '/inventory',
        icon: Boxes,
        roles: ['super_admin', 'pharmacist', 'warehouse_manager', 'qc_officer', 'auditor'],
      },
      {
        label: 'Warehouses',
        path: '/warehouses',
        icon: Warehouse,
        roles: ['super_admin', 'warehouse_manager', 'auditor'],
      },
      {
        label: 'Batches & Expiry',
        path: '/batches',
        icon: Activity,
        roles: ['super_admin', 'pharmacist', 'warehouse_manager', 'qc_officer', 'auditor'],
      },
      {
        label: 'Cold Chain & QC',
        path: '/quality',
        icon: ThermometerSnowflake,
        roles: ['super_admin', 'warehouse_manager', 'qc_officer', 'auditor'],
      },
    ],
  },
  {
    title: 'Supply Chain',
    items: [
      {
        label: 'Suppliers',
        path: '/suppliers',
        icon: Building2,
        roles: ['super_admin', 'warehouse_manager', 'supplier', 'finance_manager', 'auditor'],
      },
      {
        label: 'Procurement',
        path: '/procurement',
        icon: ShoppingCart,
        roles: ['super_admin', 'warehouse_manager', 'supplier', 'finance_manager', 'auditor'],
      },
      {
        label: 'Orders & Dispatch',
        path: '/orders',
        icon: ClipboardCheck,
        roles: ['super_admin', 'pharmacist', 'warehouse_manager', 'distributor', 'auditor'],
      },
      {
        label: 'Shipments',
        path: '/shipments',
        icon: Truck,
        roles: ['super_admin', 'warehouse_manager', 'distributor', 'auditor'],
      },
    ],
  },
  {
    title: 'Finance & Governance',
    items: [
      {
        label: 'Billing & Invoices',
        path: '/billing',
        icon: Receipt,
        roles: ['super_admin', 'finance_manager', 'supplier', 'distributor', 'auditor'],
      },
      {
        label: 'Financial Reports',
        path: '/reports',
        icon: FileSpreadsheet,
        roles: ['super_admin', 'finance_manager', 'auditor'],
      },
      {
        label: 'Users & Roles',
        path: '/admin/users',
        icon: Users,
        roles: ['super_admin'],
      },
      {
        label: 'Audit Logs',
        path: '/admin/audit-logs',
        icon: ShieldAlert,
        roles: ['super_admin', 'auditor'],
      },
    ],
  },
];

export function getNavigationForRole(role: UserRole): NavSection[] {
  return NAVIGATION_SECTIONS.map((section) => ({
    ...section,
    items: section.items.filter((item) => item.roles.includes(role)),
  })).filter((section) => section.items.length > 0);
}
