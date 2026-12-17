import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  ArrowLeftRight,
  Bell,
  Bot,
  CalendarDays,
  Check,
  CheckCheck,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PiggyBank,
  ReceiptText,
  Repeat,
  Settings,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../api/client";
import type { NotificationCenterResponse } from "../types";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/transactions", label: "Transactions", icon: ArrowLeftRight },
  { to: "/analytics", label: "ML & Forecasting", icon: TrendingUp },
  { to: "/calendar", label: "Financial Calendar", icon: CalendarDays },
  { to: "/copilot", label: "AI Copilot", icon: Bot },
  { to: "/budgets", label: "Smart Budgets", icon: PiggyBank },
  { to: "/subscriptions", label: "Subscriptions", icon: Repeat },
  { to: "/goals", label: "Savings Goals", icon: Target },
  { to: "/receipts", label: "Receipt Scanner", icon: ReceiptText },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const AppLayout: React.FC = () => {
  const { user, preferences, theme, setTheme, logout, updateLocalPrefs } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifData, setNotifData] = useState<NotificationCenterResponse | null>(null);
  const navigate = useNavigate();

  const loadNotifications = async () => {
    try {
      const res = await apiFetch<NotificationCenterResponse>("/notifications");
      setNotifData(res);
    } catch {
      // ignore background notification errors
    }
  };

  useEffect(() => {
    loadNotifications();
  }, []);

  const markRead = async (id: number) => {
    await apiFetch(`/notifications/${id}/read`, { method: "POST" });
    await loadNotifications();
  };

  const markAllRead = async () => {
    await apiFetch("/notifications/read-all", { method: "POST" });
    await loadNotifications();
  };

  const dismissNotif = async (id: number) => {
    await apiFetch(`/notifications/${id}/dismiss`, { method: "POST" });
    await loadNotifications();
  };

  const toggleTheme = async () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      const updated = await apiFetch<typeof preferences>("/preferences", {
        method: "PATCH",
        body: JSON.stringify({ theme: next }),
      });
      if (updated) updateLocalPrefs(updated);
    } catch {
      // keep local theme even if offline
    }
  };

  const handleLogout = () => {
    logout();
    navigate("/auth");
  };

  const unreadCount = notifData?.unread_count || 0;

  const NotificationBell = (
    <div className="relative">
      <button
        onClick={() => {
          const next = !notifOpen;
          setNotifOpen(next);
          if (next) loadNotifications();
        }}
        className="relative p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        aria-label="Open notification center"
      >
        <Bell className="h-4 w-4" />
        {unreadCount > 0 && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        )}
      </button>

      {notifOpen && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setNotifOpen(false)} />
          <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl z-50 overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800">
              <div>
                <h3 className="text-sm font-bold">Notification Center</h3>
                <p className="text-[11px] text-slate-500">{unreadCount} unread alert(s)</p>
              </div>
              {unreadCount > 0 && (
                <button
                  onClick={markAllRead}
                  className="text-xs font-semibold text-brand-500 hover:underline flex items-center gap-1"
                >
                  <CheckCheck className="h-3.5 w-3.5" /> Mark all read
                </button>
              )}
            </div>

            <div className="max-h-96 overflow-y-auto divide-y divide-slate-200/70 dark:divide-slate-800">
              {!notifData || notifData.notifications.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500">
                  All caught up! No budget, subscription, anomaly, or goal alerts right now.
                </div>
              ) : (
                notifData.notifications.map((n) => (
                  <div
                    key={n.id}
                    className={`p-3.5 text-xs space-y-1.5 transition ${
                      n.is_read ? "opacity-75" : "bg-brand-500/5"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          if (!n.is_read) markRead(n.id);
                          if (n.action_url) {
                            setNotifOpen(false);
                            navigate(n.action_url);
                          }
                        }}
                        className="text-left font-semibold text-slate-900 dark:text-white hover:text-brand-500"
                      >
                        {n.title}
                      </button>
                      <div className="flex items-center gap-1 shrink-0">
                        {!n.is_read && (
                          <button
                            onClick={() => markRead(n.id)}
                            className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-emerald-500"
                            title="Mark as read"
                          >
                            <Check className="h-3 w-3" />
                          </button>
                        )}
                        <button
                          onClick={() => dismissNotif(n.id)}
                          className="p-1 rounded hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-400"
                          title="Dismiss"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    </div>
                    <p className="text-slate-600 dark:text-slate-400 leading-relaxed">{n.message}</p>
                    <span className="inline-block text-[10px] uppercase tracking-wider font-semibold text-slate-400">
                      {n.notification_type.replace("_", " ")} · {n.severity}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );

  const SidebarContent = (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-5 h-16 border-b border-slate-200 dark:border-slate-800/80">
        <NavLink to="/dashboard" className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-brand-500 to-emerald-500 flex items-center justify-center text-white shadow-md shadow-brand-500/20">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <span className="font-bold text-lg tracking-tight text-slate-900 dark:text-white">
              FinSight
            </span>
            <span className="block text-[10px] uppercase tracking-widest text-slate-500 dark:text-slate-400 font-semibold -mt-0.5">
              Intelligence
            </span>
          </div>
        </NavLink>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                isActive
                  ? "bg-brand-500/12 text-brand-600 dark:text-brand-400 border border-brand-500/20 shadow-sm"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-slate-100"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-slate-200 dark:border-slate-800/80 space-y-3">
        <div className="flex items-center justify-between px-2">
          <div className="min-w-0">
            <p className="text-sm font-semibold text-slate-900 dark:text-white truncate">
              {user?.full_name}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 truncate">{user?.email}</p>
          </div>
          <span className="text-xs font-mono px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
            {preferences?.currency || "INR"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={toggleTheme}
            className="flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-medium border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            <span>{theme === "dark" ? "Light" : "Dark"}</span>
          </button>
          <button
            onClick={handleLogout}
            className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border border-rose-500/25 text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 transition"
            title="Sign out"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Sign Out</span>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-slate-200 dark:border-slate-800/80 bg-white dark:bg-slate-900/50 sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-72 max-w-[85vw] bg-white dark:bg-slate-900 h-full shadow-2xl z-10">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar (desktop notifications + mobile nav) */}
        <header className="flex items-center justify-between h-14 px-4 sm:px-6 lg:px-8 border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="lg:hidden font-bold text-base">FinSight</span>
            <span className="hidden lg:inline text-xs font-medium text-slate-500 dark:text-slate-400">
              Personal Finance Intelligence Platform
            </span>
          </div>

          <div className="flex items-center gap-2">
            {NotificationBell}
            <button
              onClick={toggleTheme}
              className="lg:hidden p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
