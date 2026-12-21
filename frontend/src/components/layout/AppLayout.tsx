import { AnimatePresence, motion } from 'framer-motion';
import { Activity, X } from 'lucide-react';
import React, { useState } from 'react';

import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

import { TopHeader } from './TopHeader';

interface AppLayoutProps {
  children: React.ReactNode;
  sidebar?: (props: { collapsed: boolean; onNavigate?: () => void }) => React.ReactNode;
  pageTitle?: string;
}

export function AppLayout({ children, sidebar, pageTitle }: AppLayoutProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const defaultSidebar = (collapsed: boolean) => (
    <div className="flex h-full flex-col justify-between p-4 text-white">
      <div>
        <div className="flex items-center gap-3 px-2 py-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal text-white">
            <Activity className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="overflow-hidden">
              <p className="truncate text-base font-bold tracking-tight">PharmaTrack</p>
              <p className="truncate text-xs text-slate-300">Supply Chain</p>
            </div>
          )}
        </div>
      </div>
      {!collapsed && (
        <p className="px-2 text-xs text-slate-400">Enterprise Edition v1.0</p>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          'hidden shrink-0 border-r border-navy-light bg-navy transition-all duration-200 lg:block',
          sidebarCollapsed ? 'w-20' : 'w-64',
        )}
      >
        {sidebar ? sidebar({ collapsed: sidebarCollapsed }) : defaultSidebar(sidebarCollapsed)}
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileMenuOpen(false)}
              className="fixed inset-0 bg-black/50"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ duration: 0.2 }}
              className="relative z-10 flex w-64 flex-col bg-navy text-white shadow-xl"
            >
              <div className="flex items-center justify-end p-2">
                <Button
                  variant="ghost"
                  size="icon"
                  className="text-white hover:bg-navy-light"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close navigation menu"
                >
                  <X className="h-5 w-5" />
                </Button>
              </div>
              {sidebar
                ? sidebar({ collapsed: false, onNavigate: () => setMobileMenuOpen(false) })
                : defaultSidebar(false)}
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <TopHeader
          sidebarCollapsed={sidebarCollapsed}
          onToggleSidebarCollapse={() => setSidebarCollapsed((prev) => !prev)}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          title={pageTitle}
        />

        <main className="flex-1 p-4 sm:p-6">
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2 }}
            className="mx-auto max-w-7xl space-y-6"
          >
            {children}
          </motion.div>
        </main>

        <footer className="border-t bg-card px-4 py-3 text-xs text-muted-foreground sm:px-6">
          PharmaTrack Supply Chain Platform — Synthetic demonstration data only; not for clinical
          prescriptions or medical advice.
        </footer>
      </div>
    </div>
  );
}
