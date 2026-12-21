import {
  Bell,
  CheckCheck,
  LogIn,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Sun,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/contexts/AuthContext';
import { useTheme } from '@/contexts/ThemeContext';
import {
  notificationsService,
  type NotificationItem,
  type UnreadCount,
} from '@/services/notificationsService';
import { systemService, type GlobalSearchItem } from '@/services/systemService';

interface TopHeaderProps {
  sidebarCollapsed: boolean;
  onToggleSidebarCollapse: () => void;
  onOpenMobileMenu: () => void;
  title?: string;
}

export function TopHeader({
  sidebarCollapsed,
  onToggleSidebarCollapse,
  onOpenMobileMenu,
  title = 'Operations Overview',
}: TopHeaderProps) {
  const { theme, toggleTheme } = useTheme();
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();

  const [notifOpen, setNotifOpen] = useState(false);
  const [counts, setCounts] = useState<UnreadCount>({ unread_count: 0, critical_unread: 0 });
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<GlobalSearchItem[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    if (!isAuthenticated || !user) {
      setCounts({ unread_count: 0, critical_unread: 0 });
      setNotifications([]);
      return;
    }
    let active = true;
    void notificationsService
      .getUnreadCount()
      .then((res) => {
        if (active) setCounts(res);
      })
      .catch(() => {
        /* ignore background polling errors when offline */
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, user]);

  useEffect(() => {
    if (!notifOpen || !isAuthenticated || !user) return;
    let active = true;
    void notificationsService
      .list()
      .then((res) => {
        if (active) setNotifications(res.results.slice(0, 8));
      })
      .catch(() => {
        /* ignore fetch errors */
      });
    return () => {
      active = false;
    };
  }, [notifOpen, isAuthenticated, user]);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!isAuthenticated || trimmed.length < 2) {
      setSearchResults([]);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      void systemService
        .globalSearch(trimmed, 4)
        .then((res) => {
          if (active) {
            setSearchResults(res.results);
            setSearchOpen(true);
          }
        })
        .catch(() => {
          if (active) setSearchResults([]);
        });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [searchQuery, isAuthenticated]);

  async function handleMarkRead(id: string) {
    try {
      await notificationsService.markRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      setCounts((prev) => ({ ...prev, unread_count: Math.max(0, prev.unread_count - 1) }));
    } catch {
      /* no-op */
    }
  }

  async function handleMarkAllRead() {
    try {
      await notificationsService.markAllRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setCounts({ unread_count: 0, critical_unread: 0 });
    } catch {
      /* no-op */
    }
  }

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b bg-card/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-card/80 sm:px-6">
      <div className="flex items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </Button>

        <Button
          variant="ghost"
          size="icon"
          className="hidden lg:inline-flex"
          onClick={onToggleSidebarCollapse}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {sidebarCollapsed ? (
            <PanelLeftOpen className="h-5 w-5" />
          ) : (
            <PanelLeftClose className="h-5 w-5" />
          )}
        </Button>

        <div>
          <h2 className="text-base font-semibold tracking-tight sm:text-lg">{title}</h2>
        </div>
      </div>

      <div className="relative flex items-center gap-2 sm:gap-3">
        <div className="relative hidden md:block">
          <div className="flex items-center rounded-md border border-border bg-background px-2.5 py-1">
            <Search className="mr-1.5 h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
            <input
              type="search"
              aria-label="Global search"
              placeholder="Search SKUs, batches, orders..."
              value={searchQuery}
              onFocus={() => {
                if (searchResults.length > 0) setSearchOpen(true);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') {
                  setSearchOpen(false);
                }
              }}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-44 bg-transparent text-xs text-foreground placeholder:text-muted-foreground focus:outline-none lg:w-60"
            />
            {searchQuery && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => {
                  setSearchQuery('');
                  setSearchResults([]);
                  setSearchOpen(false);
                }}
                className="text-muted-foreground hover:text-foreground"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {searchOpen && searchQuery.trim().length >= 2 && (
            <div
              role="region"
              aria-label="Global search results"
              className="absolute right-0 mt-2 w-80 rounded-xl border border-border bg-card p-2 shadow-lg"
            >
              {searchResults.length === 0 ? (
                <p className="py-3 text-center text-xs text-muted-foreground">
                  No matching supply chain records.
                </p>
              ) : (
                <ul className="max-h-72 space-y-1 overflow-y-auto">
                  {searchResults.map((item) => (
                    <li key={`${item.entity_type}-${item.id}`}>
                      <button
                        type="button"
                        onClick={() => {
                          setSearchOpen(false);
                          navigate(item.route);
                        }}
                        className="flex w-full items-start justify-between rounded-lg p-2 text-left text-xs hover:bg-accent"
                      >
                        <div>
                          <div className="font-semibold">{item.title}</div>
                          <div className="text-[11px] text-muted-foreground">{item.subtitle}</div>
                        </div>
                        <Badge variant="outline" className="ml-2 shrink-0 text-[10px]">
                          {item.entity_type}
                        </Badge>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>

        <Badge variant="outline" className="hidden xl:inline-flex">
          Supply Chain Online
        </Badge>

        <Button
          variant="ghost"
          size="icon"
          onClick={toggleTheme}
          aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
        >
          {theme === 'dark' ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </Button>

        <div className="relative">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Notifications"
            aria-expanded={notifOpen}
            onClick={() => setNotifOpen((prev) => !prev)}
            className="relative"
          >
            <Bell className="h-5 w-5" />
            {counts.unread_count > 0 && (
              <span
                aria-label={`${counts.unread_count} unread notifications`}
                className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white"
              >
                {counts.unread_count > 99 ? '99+' : counts.unread_count}
              </span>
            )}
          </Button>

          {notifOpen && (
            <div
              role="region"
              aria-label="Notification Center"
              className="absolute right-0 mt-2 w-80 rounded-xl border border-border bg-card p-3 shadow-lg"
            >
              <div className="mb-2 flex items-center justify-between border-b pb-2">
                <span className="text-sm font-semibold">Alerts ({counts.unread_count} unread)</span>
                {isAuthenticated && notifications.length > 0 && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => void handleMarkAllRead()}
                    className="h-7 gap-1 px-2 text-xs"
                  >
                    <CheckCheck className="h-3.5 w-3.5" />
                    Mark all read
                  </Button>
                )}
              </div>

              {!isAuthenticated ? (
                <p className="py-4 text-center text-xs text-muted-foreground">
                  Sign in to view role-targeted alerts.
                </p>
              ) : notifications.length === 0 ? (
                <p className="py-4 text-center text-xs text-muted-foreground">
                  All caught up — no active alerts.
                </p>
              ) : (
                <div className="max-h-72 space-y-2 overflow-y-auto">
                  {notifications.map((item) => (
                    <div
                      key={item.id}
                      className={`rounded-lg border p-2.5 text-xs ${
                        item.is_read ? 'opacity-65' : 'border-teal/40 bg-teal/5'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold">{item.title}</span>
                        <Badge
                          variant={
                            item.severity === 'critical'
                              ? 'danger'
                              : item.severity === 'warning'
                                ? 'warning'
                                : 'secondary'
                          }
                        >
                          {item.severity}
                        </Badge>
                      </div>
                      <p className="mt-1 text-muted-foreground">{item.message}</p>
                      {!item.is_read && (
                        <button
                          type="button"
                          onClick={() => void handleMarkRead(item.id)}
                          className="mt-1.5 text-[11px] font-medium text-teal hover:underline"
                        >
                          Mark read
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {isAuthenticated && user ? (
          <div className="flex items-center gap-2 border-l pl-3">
            <Link to="/profile" className="hidden text-xs font-medium hover:underline md:inline">
              {user.full_name}
            </Link>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void logout()}
              aria-label="Log out"
              className="gap-1.5"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </Button>
          </div>
        ) : (
          <Link to="/login">
            <Button variant="outline" size="sm" className="gap-1.5">
              <LogIn className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign In</span>
            </Button>
          </Link>
        )}
      </div>
    </header>
  );
}
