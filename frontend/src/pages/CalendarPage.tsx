import React, { useEffect, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, Repeat, Target, Wallet } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, ErrorBanner, LoadingState } from "../components/UI";
import type { CalendarEvent, FinancialCalendarResponse } from "../types";
import { formatCurrency, formatMonthLabel } from "../utils/format";

function shiftMonth(ym: string, delta: number): string {
  const [y, m] = ym.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

export const CalendarPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [month, setMonth] = useState(() => new Date().toISOString().slice(0, 7));
  const [data, setData] = useState<FinancialCalendarResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCalendar = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<FinancialCalendarResponse>(`/analytics/calendar?month=${month}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load financial calendar");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCalendar();
  }, [month]);

  if (loading) return <LoadingState label="Building financial calendar..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadCalendar} />;
  if (!data) return null;

  const [yr, mo] = month.split("-").map(Number);
  const firstWeekday = new Date(yr, mo - 1, 1).getDay();
  const daysInMonth = new Date(yr, mo, 0).getDate();

  const eventsByDay: Record<number, CalendarEvent[]> = {};
  for (const ev of data.events) {
    const dayNum = Number(ev.event_date.split("-")[2]);
    eventsByDay[dayNum] = eventsByDay[dayNum] || [];
    eventsByDay[dayNum].push(ev);
  }

  const eventStyle = (ev: CalendarEvent) => {
    if (ev.event_type === "salary") return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    if (ev.event_type === "subscription_renewal" || ev.event_type === "recurring_payment")
      return "bg-brand-500/15 text-brand-700 dark:text-brand-300";
    if (ev.event_type === "goal_deadline") return "bg-amber-500/15 text-amber-700 dark:text-amber-300";
    return "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <CalendarDays className="h-6 w-6 text-brand-500" /> Financial Calendar
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Recurring payments, salary dates, subscription renewals, and savings goal deadlines
          </p>
        </div>

        <div className="flex items-center gap-2 self-start">
          <button
            onClick={() => setMonth((m) => shiftMonth(m, -1))}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Previous month"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <input
            type="month"
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm font-semibold"
          />
          <button
            onClick={() => setMonth((m) => shiftMonth(m, 1))}
            className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Next month"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Monthly Calendar KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Salary / Recurring Inflow</span>
            <Wallet className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="text-xl font-bold tabular-nums mt-1 text-emerald-500">
            {formatCurrency(data.summary.total_salary_inflow, currency, locale)}
          </p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Recurring Outflows</span>
            <Repeat className="h-4 w-4 text-rose-500" />
          </div>
          <p className="text-xl font-bold tabular-nums mt-1 text-rose-500">
            {formatCurrency(data.summary.total_recurring_outflow, currency, locale)}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-slate-500">Upcoming Renewals</p>
          <p className="text-xl font-bold tabular-nums mt-1">{data.summary.upcoming_renewals_count}</p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Goal Deadlines</span>
            <Target className="h-4 w-4 text-amber-500" />
          </div>
          <p className="text-xl font-bold tabular-nums mt-1">{data.summary.goal_deadlines_count}</p>
        </Card>
      </div>

      {/* Calendar Grid */}
      <Card className="p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h2 className="font-bold text-base">{formatMonthLabel(month)} Schedule</h2>
          <div className="flex flex-wrap gap-2 text-[11px]">
            <Badge variant="success">Salary</Badge>
            <Badge variant="info">Subscription / Recurring</Badge>
            <Badge variant="warning">Goal Deadline</Badge>
          </div>
        </div>

        <div className="grid grid-cols-7 gap-1.5 text-center text-xs font-semibold text-slate-500 mb-2">
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
            <div key={d} className="py-1">
              {d}
            </div>
          ))}
        </div>

        <div className="grid grid-cols-7 gap-1.5">
          {Array.from({ length: firstWeekday }).map((_, i) => (
            <div key={`empty-${i}`} className="min-h-[86px] rounded-xl bg-slate-50/40 dark:bg-slate-900/20" />
          ))}
          {Array.from({ length: daysInMonth }, (_, idx) => {
            const day = idx + 1;
            const dayEvents = eventsByDay[day] || [];
            // Prioritize key events first in grid cells
            const prioritized = [
              ...dayEvents.filter((e) => e.event_type !== "transaction"),
              ...dayEvents.filter((e) => e.event_type === "transaction"),
            ];
            return (
              <div
                key={day}
                className="min-h-[86px] rounded-xl border border-slate-200/80 dark:border-slate-800/80 p-1.5 flex flex-col gap-1 overflow-hidden"
              >
                <span className="text-[11px] font-bold text-slate-500 px-1">{day}</span>
                {prioritized.slice(0, 3).map((ev) => (
                  <div
                    key={ev.id}
                    className={`px-1.5 py-0.5 rounded text-[10px] font-medium truncate ${eventStyle(ev)}`}
                    title={`${ev.title}${ev.amount != null ? ` (${formatCurrency(ev.amount, currency, locale)})` : ""}`}
                  >
                    {ev.title}
                  </div>
                ))}
                {prioritized.length > 3 && (
                  <span className="text-[10px] text-slate-400 px-1">+{prioritized.length - 3} more</span>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Chronological Agenda */}
      <Card className="p-6 space-y-3">
        <h2 className="font-bold text-base">Key Scheduled Events ({formatMonthLabel(month)})</h2>
        {data.events.filter((e) => e.event_type !== "transaction").length === 0 ? (
          <p className="text-sm text-slate-500">
            No scheduled salary dates, recurring renewals, or goal deadlines in {month}.
          </p>
        ) : (
          <div className="space-y-2">
            {data.events
              .filter((e) => e.event_type !== "transaction")
              .map((ev) => (
                <div
                  key={ev.id}
                  className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-sm"
                >
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-slate-500">{ev.event_date}</span>
                    <div>
                      <p className="font-semibold">{ev.title}</p>
                      <p className="text-xs text-slate-500">
                        {ev.event_type.replace("_", " ")} · {ev.status}
                      </p>
                    </div>
                  </div>
                  {ev.amount != null && (
                    <span
                      className={`font-bold tabular-nums ${
                        ev.direction === "income"
                          ? "text-emerald-500"
                          : ev.direction === "expense"
                          ? "text-rose-500"
                          : ""
                      }`}
                    >
                      {ev.direction === "income" ? "+" : ev.direction === "expense" ? "-" : ""}
                      {formatCurrency(ev.amount, currency, locale)}
                    </span>
                  )}
                </div>
              ))}
          </div>
        )}
      </Card>
    </div>
  );
};
