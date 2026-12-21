import { Activity } from 'lucide-react';
import { NavLink } from 'react-router-dom';

import { getNavigationForRole, type UserRole } from '@/config/navigation';
import { cn } from '@/lib/utils';

interface SidebarNavProps {
  collapsed: boolean;
  role?: UserRole;
  onNavigate?: () => void;
}

export function SidebarNav({ collapsed, role = 'super_admin', onNavigate }: SidebarNavProps) {
  const sections = getNavigationForRole(role);

  return (
    <div className="flex h-full flex-col justify-between text-white">
      <div className="space-y-4 overflow-y-auto px-3 py-4">
        <div className={cn('flex items-center gap-3 px-2 py-1', collapsed && 'justify-center')}>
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

        <nav aria-label="Primary Navigation" className="space-y-5">
          {sections.map((section) => (
            <div key={section.title} className="space-y-1">
              {!collapsed && (
                <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  {section.title}
                </p>
              )}
              <ul className="space-y-1">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.path}>
                      <NavLink
                        to={item.path}
                        end={item.path === '/'}
                        onClick={onNavigate}
                        aria-label={item.label}
                        title={collapsed ? item.label : undefined}
                        className={({ isActive }) =>
                          cn(
                            'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal',
                            collapsed && 'justify-center px-2',
                            isActive
                              ? 'bg-teal text-white shadow-sm'
                              : 'text-slate-200 hover:bg-navy-light hover:text-white',
                          )
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      {!collapsed && (
        <div className="border-t border-navy-light px-4 py-3 text-xs text-slate-400">
          Role:{' '}
          <span className="font-medium capitalize text-slate-200">{role.replace('_', ' ')}</span>
        </div>
      )}
    </div>
  );
}
