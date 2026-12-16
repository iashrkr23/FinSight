import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertCircle, Check, Pause, RefreshCw, Repeat, Trash2, X } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "../components/UI";
import type { SubscriptionSummary } from "../types";
import { formatCurrency, formatMonthLabel } from "../utils/format";

export const SubscriptionsPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [data, setData] = useState<SubscriptionSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSubs = async (scan = false) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<SubscriptionSummary>(
        scan ? "/subscriptions/detect" : "/subscriptions",
        { method: scan ? "POST" : "GET" }
      );
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load subscriptions");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSubs(false);
  }, []);

  const updateStatus = async (id: number, status: string) => {
    await apiFetch(`/subscriptions/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await loadSubs(false);
  };

  const removeSub = async (id: number) => {
    await apiFetch(`/subscriptions/${id}`, { method: "DELETE" });
    await loadSubs(false);
  };

  if (loading) return <LoadingState label="Analyzing recurring payment patterns..." />;
  if (error) return <ErrorBanner message={error} onRetry={() => loadSubs(false)} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Subscription & Recurring Intelligence</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Automatically detects recurring merchants, cadence, upcoming charges, and potentially forgotten plans
          </p>
        </div>
        <button
          onClick={() => loadSubs(true)}
          className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-2 self-start"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Scan Transactions for Subscriptions
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">Monthly Recurring Cost</p>
          <p className="text-2xl font-bold tabular-nums mt-1">
            {formatCurrency(data.total_monthly_cost, currency, locale)}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">Annualized Cost</p>
          <p className="text-2xl font-bold tabular-nums mt-1 text-rose-500">
            {formatCurrency(data.total_annual_cost, currency, locale)}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">Active / Detected</p>
          <p className="text-2xl font-bold tabular-nums mt-1">
            {data.active_count} <span className="text-sm font-normal text-slate-500">/ {data.detected_count} pending</span>
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">Potentially Forgotten</p>
          <p className="text-2xl font-bold tabular-nums mt-1 text-amber-500">{data.forgotten_count}</p>
        </Card>
      </div>

      {/* Trend & Upcoming 30 Days */}
      {data.subscriptions.length > 0 && (
        <div className="grid lg:grid-cols-12 gap-6">
          <Card className="lg:col-span-7 p-6">
            <h2 className="font-bold text-base mb-4">Recurring Spending Trend</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.monthly_trend.map((p) => ({ ...p, label: formatMonthLabel(p.month) }))}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => formatCurrency(v, currency, locale, true)} />
                  <Tooltip formatter={(val: number) => formatCurrency(val, currency, locale)} />
                  <Bar dataKey="amount" name="Recurring Spend" fill="#6366f1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-5 p-6 space-y-3">
            <h2 className="font-bold text-base">Upcoming Payments (Next 30 Days)</h2>
            {data.upcoming_30d.length === 0 ? (
              <p className="text-sm text-slate-500">No payments due in the next 30 days.</p>
            ) : (
              <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
                {data.upcoming_30d.map((u) => (
                  <div
                    key={u.subscription_id}
                    className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800"
                  >
                    <div>
                      <p className="text-sm font-semibold">{u.merchant}</p>
                      <p className="text-xs text-slate-500">Due {u.due_date} · {u.billing_cycle}</p>
                    </div>
                    <span className="font-bold text-sm tabular-nums">
                      {formatCurrency(u.amount, currency, locale)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* Subscription Cards */}
      {data.subscriptions.length === 0 ? (
        <EmptyState
          icon={<Repeat className="h-6 w-6" />}
          title="No Recurring Subscriptions Detected"
          description="As monthly or weekly bills repeat across transactions, FinSight automatically flags them here."
        />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {data.subscriptions.map((sub) => (
            <Card key={sub.id} className="p-5 flex flex-col justify-between gap-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-bold text-base">{sub.merchant}</h3>
                    <Badge
                      variant={
                        sub.status === "active"
                          ? "success"
                          : sub.status === "detected"
                          ? "info"
                          : "neutral"
                      }
                    >
                      {sub.status}
                    </Badge>
                    {sub.is_potentially_forgotten && (
                      <Badge variant="warning">
                        <AlertCircle className="h-3 w-3" /> Potentially Forgotten
                      </Badge>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                    {sub.category_name || "Subscription"} · {sub.billing_cycle} · Confidence{" "}
                    {(sub.confidence_score * 100).toFixed(0)}%
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Last charged: {sub.last_charged_date || "—"} · Next: {sub.next_billing_date || "—"}
                  </p>
                </div>

                <div className="text-right shrink-0">
                  <p className="text-lg font-bold tabular-nums">{formatCurrency(sub.amount, currency, locale)}</p>
                  <p className="text-[11px] text-slate-500 tabular-nums">
                    {formatCurrency(sub.annual_equivalent, currency, locale)}/yr
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                {sub.status === "detected" && (
                  <button
                    onClick={() => updateStatus(sub.id, "active")}
                    className="px-3 py-1.5 rounded-lg bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 text-xs font-semibold flex items-center gap-1"
                  >
                    <Check className="h-3.5 w-3.5" /> Confirm
                  </button>
                )}
                {sub.status !== "paused" && (
                  <button
                    onClick={() => updateStatus(sub.id, "paused")}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold flex items-center gap-1"
                  >
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </button>
                )}
                <button
                  onClick={() => updateStatus(sub.id, "dismissed")}
                  className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold flex items-center gap-1"
                >
                  <X className="h-3.5 w-3.5" /> Dismiss
                </button>
                <button
                  onClick={() => removeSub(sub.id)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500"
                  title="Delete"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
