import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Bot,
  Calendar,
  FileDown,
  HeartPulse,
  PiggyBank,
  Repeat,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { apiDownloadFile, apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "../components/UI";
import type { DashboardResponse, FinancialHealthScoreResponse, ForecastResponse } from "../types";
import { formatCurrency, formatMonthLabel } from "../utils/format";

export const DashboardPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [monthsRange, setMonthsRange] = useState<number>(6);
  const [selectedMonth, setSelectedMonth] = useState<string>("");
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [healthScore, setHealthScore] = useState<FinancialHealthScoreResponse | null>(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ months_range: String(monthsRange) });
      if (selectedMonth) params.set("month", selectedMonth);
      const hsQuery = selectedMonth ? `?month=${selectedMonth}` : "";
      const [dashRes, fcRes, hsRes] = await Promise.all([
        apiFetch<DashboardResponse>(`/analytics/dashboard?${params.toString()}`),
        apiFetch<ForecastResponse>("/ml/forecast"),
        apiFetch<FinancialHealthScoreResponse>(`/analytics/health-score${hsQuery}`),
      ]);
      setData(dashRes);
      setForecast(fcRes);
      setHealthScore(hsRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    try {
      const monthParam = selectedMonth || (data?.period_label.length === 7 ? data.period_label : "");
      const qs = monthParam ? `?month=${monthParam}` : "";
      await apiDownloadFile(`/reports/monthly-pdf${qs}`, `finsight_report_${monthParam || "latest"}.pdf`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to download PDF report");
    } finally {
      setDownloadingPdf(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [monthsRange, selectedMonth]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} onRetry={loadDashboard} />;
  if (!data) return null;

  const { kpis } = data;
  const hasTransactions = data.monthly_series.length > 0;

  return (
    <div className="space-y-6">
      {/* Header & Period Filters */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Financial Intelligence Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Active Period: <span className="font-semibold text-slate-700 dark:text-slate-200">{data.period_label}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            <input
              type="month"
              value={selectedMonth}
              onChange={(e) => setSelectedMonth(e.target.value)}
              className="bg-transparent focus:outline-none text-slate-700 dark:text-slate-200"
              aria-label="Filter by month"
            />
            {selectedMonth && (
              <button
                onClick={() => setSelectedMonth("")}
                className="text-brand-500 hover:underline font-medium"
              >
                Reset
              </button>
            )}
          </div>
          <select
            value={monthsRange}
            onChange={(e) => setMonthsRange(Number(e.target.value))}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-medium focus:outline-none"
          >
            <option value={6}>Last 6 Months</option>
            <option value={9}>Last 9 Months</option>
            <option value={12}>Last 12 Months</option>
          </select>
          <button
            onClick={handleDownloadPdf}
            disabled={downloadingPdf}
            className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-semibold flex items-center gap-1.5 transition disabled:opacity-50"
          >
            <FileDown className="h-3.5 w-3.5 text-brand-500" />
            {downloadingPdf ? "Generating PDF..." : "Monthly PDF Report"}
          </button>
          <Link
            to="/copilot"
            className="px-3.5 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-1.5 transition"
          >
            <Bot className="h-3.5 w-3.5" /> Ask AI Copilot
          </Link>
        </div>
      </div>

      {!hasTransactions ? (
        <EmptyState
          icon={<Wallet className="h-6 w-6" />}
          title="No transactions recorded yet"
          description="Add your first income or expense transaction, import a CSV bank statement, or scan a receipt to unlock FinSight analytics and ML insights."
          action={
            <Link
              to="/transactions"
              className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-500 transition"
            >
              Add Transactions
            </Link>
          }
        />
      ) : (
        <>
          {/* 5 Overview KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Total Net Balance</span>
                <Wallet className="h-4 w-4 text-brand-500" />
              </div>
              <p className={`text-2xl font-bold tabular-nums mt-2 ${kpis.total_balance < 0 ? "text-rose-500" : ""}`}>
                {formatCurrency(kpis.total_balance, currency, locale)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">Cumulative all-time net</p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Monthly Income</span>
                <ArrowUpRight className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="text-2xl font-bold tabular-nums mt-2 text-emerald-600 dark:text-emerald-400">
                {formatCurrency(kpis.monthly_income, currency, locale)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {kpis.mom_income_change_pct !== null
                  ? `${kpis.mom_income_change_pct >= 0 ? "+" : ""}${kpis.mom_income_change_pct}% vs prior month`
                  : "Baseline month"}
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Monthly Expenses</span>
                <ArrowDownRight className="h-4 w-4 text-rose-500" />
              </div>
              <p className="text-2xl font-bold tabular-nums mt-2 text-rose-600 dark:text-rose-400">
                {formatCurrency(kpis.monthly_expenses, currency, locale)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {kpis.mom_expense_change_pct !== null
                  ? `${kpis.mom_expense_change_pct >= 0 ? "+" : ""}${kpis.mom_expense_change_pct}% MoM`
                  : "Baseline month"}
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Monthly Savings</span>
                <PiggyBank className="h-4 w-4 text-sky-500" />
              </div>
              <p className="text-2xl font-bold tabular-nums mt-2">
                {formatCurrency(kpis.monthly_savings, currency, locale)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {forecast?.sufficient_data && forecast.predicted_next_month_expense
                  ? `Next mo est. spend: ${formatCurrency(forecast.predicted_next_month_expense, currency, locale)}`
                  : "Income minus expenses"}
              </p>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Savings Rate</span>
                <TrendingUp className="h-4 w-4 text-brand-500" />
              </div>
              <p className="text-2xl font-bold tabular-nums mt-2">{kpis.savings_rate.toFixed(1)}%</p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {kpis.savings_rate >= 20 ? "Healthy target (>=20%)" : "Below 20% target"}
              </p>
            </Card>
          </div>

          {/* Financial Health Score Panel */}
          {healthScore && (
            <Card className="p-6">
              <div className="grid lg:grid-cols-12 gap-6 items-center">
                <div className="lg:col-span-4 flex items-center gap-5">
                  <div className="relative h-24 w-24 shrink-0 rounded-full bg-gradient-to-br from-brand-500/15 to-emerald-500/15 border-4 border-brand-500/40 flex flex-col items-center justify-center">
                    <span className="text-2xl font-extrabold tabular-nums">
                      {Math.round(healthScore.total_score)}
                    </span>
                    <span className="text-[10px] uppercase tracking-wider text-slate-500">/ 100</span>
                  </div>
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <HeartPulse className="h-4 w-4 text-brand-500" />
                      <h2 className="font-bold text-base">Financial Health Score</h2>
                    </div>
                    <Badge
                      variant={
                        healthScore.total_score >= 80
                          ? "success"
                          : healthScore.total_score >= 60
                          ? "info"
                          : healthScore.total_score >= 45
                          ? "warning"
                          : "danger"
                      }
                    >
                      {healthScore.grade}
                    </Badge>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Explainable score for {healthScore.period_label}
                    </p>
                  </div>
                </div>

                <div className="lg:col-span-5 grid sm:grid-cols-2 gap-3">
                  {healthScore.components.map((comp) => {
                    const pct = (comp.score / comp.max_score) * 100;
                    const barCls =
                      comp.status === "strong"
                        ? "bg-emerald-500"
                        : comp.status === "moderate"
                        ? "bg-amber-500"
                        : "bg-rose-500";
                    return (
                      <div
                        key={comp.key}
                        className="p-3 rounded-xl border border-slate-200/80 dark:border-slate-800 space-y-1.5"
                        title={comp.explanation}
                      >
                        <div className="flex items-center justify-between text-xs font-semibold">
                          <span>{comp.name}</span>
                          <span className="tabular-nums">
                            {comp.score}/{comp.max_score}
                          </span>
                        </div>
                        <div className="h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                          <div className={`h-full rounded-full ${barCls}`} style={{ width: `${pct}%` }} />
                        </div>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">{comp.metric_label}</p>
                      </div>
                    );
                  })}
                </div>

                <div className="lg:col-span-3 space-y-2 border-t lg:border-t-0 lg:border-l border-slate-200 dark:border-slate-800 pt-4 lg:pt-0 lg:pl-5">
                  <p className="text-xs font-bold uppercase tracking-wider text-slate-500">Top Recommendations</p>
                  <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                    {healthScore.recommendations.slice(0, 3).map((rec, i) => (
                      <li key={i} className="leading-relaxed">
                        • {rec}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </Card>
          )}

          {/* Primary Charts Row: Income vs Expenses + Category Pie */}
          <div className="grid lg:grid-cols-12 gap-6">
            <Card className="lg:col-span-8 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-bold text-base">Income vs Expenses Over Time</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Monthly cashflow & net savings trajectory</p>
                </div>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.monthly_series.map((p) => ({ ...p, label: formatMonthLabel(p.month) }))}>
                    <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                    <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => formatCurrency(v, currency, locale, true)} />
                    <Tooltip formatter={(val: number) => formatCurrency(val, currency, locale)} />
                    <Legend />
                    <Bar dataKey="income" name="Income" fill="#10b981" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="expenses" name="Expenses" fill="#f43f5e" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="lg:col-span-4 p-6">
              <h2 className="font-bold text-base mb-1">Category Spending</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mb-3">
                {kpis.biggest_category
                  ? `Top: ${kpis.biggest_category} (${kpis.biggest_category_pct.toFixed(1)}%)`
                  : "Expense distribution"}
              </p>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.category_breakdown}
                      dataKey="amount"
                      nameKey="category_name"
                      innerRadius={50}
                      outerRadius={80}
                      paddingAngle={3}
                    >
                      {data.category_breakdown.map((entry) => (
                        <Cell key={entry.category_id} fill={entry.category_color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val: number) => formatCurrency(val, currency, locale)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-1.5 mt-2 max-h-28 overflow-y-auto pr-1">
                {data.category_breakdown.slice(0, 5).map((cat) => (
                  <div key={cat.category_id} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 truncate">
                      <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: cat.category_color }} />
                      <span className="truncate">{cat.category_name}</span>
                    </div>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(cat.amount, currency, locale)} ({cat.percentage.toFixed(0)}%)
                    </span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Second Charts Row: Predicted vs Actual + Budget Utilization */}
          <div className="grid lg:grid-cols-12 gap-6">
            <Card className="lg:col-span-7 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-bold text-base">Monthly Expense Trend & ML Forecast</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {forecast?.sufficient_data
                      ? `Model: ${forecast.selected_model} · Next month est: ${formatCurrency(forecast.predicted_next_month_expense, currency, locale)}`
                      : "Predicted vs actual spending (requires 3+ months)"}
                  </p>
                </div>
                <Link to="/analytics" className="text-xs font-semibold text-brand-500 hover:underline">
                  Full ML View →
                </Link>
              </div>
              <div className="h-64">
                {forecast?.sufficient_data ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={forecast.historical_vs_predicted.map((p) => ({
                        ...p,
                        label: formatMonthLabel(p.month),
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                      <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => formatCurrency(v, currency, locale, true)} />
                      <Tooltip formatter={(val: number) => formatCurrency(val, currency, locale)} />
                      <Legend />
                      <Area
                        type="monotone"
                        dataKey="actual_expense"
                        name="Actual Expense"
                        stroke="#6366f1"
                        fill="#6366f1"
                        fillOpacity={0.18}
                        strokeWidth={2}
                      />
                      <Area
                        type="monotone"
                        dataKey="predicted_expense"
                        name="ML Predicted"
                        stroke="#10b981"
                        fill="#10b981"
                        fillOpacity={0.08}
                        strokeDasharray="4 4"
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-slate-500 dark:text-slate-400">
                    {forecast?.message || "Add 3+ months of expenses to unlock ML forecasting."}
                  </div>
                )}
              </div>
            </Card>

            <Card className="lg:col-span-5 p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-bold text-base">Budget Utilization</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Alerts at 70%, 90% and 100%</p>
                </div>
                <Link to="/budgets" className="text-xs font-semibold text-brand-500 hover:underline">
                  Manage →
                </Link>
              </div>
              {data.budget_utilization.length === 0 ? (
                <p className="text-sm text-slate-500 py-8 text-center">No budgets set for {data.period_label}.</p>
              ) : (
                <div className="space-y-3.5 max-h-60 overflow-y-auto pr-1">
                  {data.budget_utilization.map((b) => {
                    const barColor =
                      b.utilization_pct >= 100
                        ? "bg-rose-500"
                        : b.utilization_pct >= 90
                        ? "bg-amber-500"
                        : b.utilization_pct >= 70
                        ? "bg-yellow-500"
                        : "bg-emerald-500";
                    return (
                      <div key={b.category_id} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span>{b.category_name}</span>
                          <span className="tabular-nums">
                            {formatCurrency(b.spent_amount, currency, locale)} /{" "}
                            {formatCurrency(b.limit_amount, currency, locale)} ({b.utilization_pct.toFixed(0)}%)
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${barColor}`}
                            style={{ width: `${Math.min(100, b.utilization_pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </div>

          {/* Intelligent Insights + Subscriptions + Savings Opportunities */}
          <div className="grid lg:grid-cols-3 gap-6">
            <Card className="p-6 space-y-3">
              <div className="flex items-center gap-2 font-bold text-base">
                <Sparkles className="h-4 w-4 text-brand-500" />
                <h2>Intelligent Insights</h2>
              </div>
              {data.insights.length === 0 ? (
                <p className="text-sm text-slate-500">No anomalies or alerts right now.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.insights.map((ins, i) => (
                    <div
                      key={i}
                      className="p-3 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-xs font-semibold">{ins.title}</span>
                        <Badge
                          variant={
                            ins.severity === "critical"
                              ? "danger"
                              : ins.severity === "warning"
                              ? "warning"
                              : "info"
                          }
                        >
                          {ins.severity}
                        </Badge>
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-400">{ins.description}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-6 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-bold text-base">
                  <Repeat className="h-4 w-4 text-sky-500" />
                  <h2>Upcoming Recurring</h2>
                </div>
                <Link to="/subscriptions" className="text-xs font-semibold text-brand-500 hover:underline">
                  View all →
                </Link>
              </div>
              {data.upcoming_subscriptions.length === 0 ? (
                <p className="text-sm text-slate-500">No recurring subscriptions detected yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.upcoming_subscriptions.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between p-3 rounded-xl border border-slate-200/80 dark:border-slate-800"
                    >
                      <div>
                        <p className="text-sm font-semibold">{s.merchant}</p>
                        <p className="text-xs text-slate-500 dark:text-slate-400">
                          {s.billing_cycle} · Next: {s.next_billing_date || "TBD"}
                        </p>
                      </div>
                      <span className="font-bold text-sm tabular-nums">
                        {formatCurrency(s.amount, currency, locale)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="p-6 space-y-3">
              <div className="flex items-center gap-2 font-bold text-base">
                <AlertTriangle className="h-4 w-4 text-emerald-500" />
                <h2>Savings Opportunities</h2>
              </div>
              {data.savings_opportunities.length === 0 ? (
                <p className="text-sm text-slate-500">Discretionary spending looks balanced.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.savings_opportunities.map((opp, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl border border-emerald-500/20 bg-emerald-500/5"
                    >
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span>Trim {opp.category} by {opp.suggested_reduction_pct}%</span>
                        <span className="text-emerald-600 dark:text-emerald-400 tabular-nums">
                          +{formatCurrency(opp.monthly_savings, currency, locale)}/mo
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 dark:text-slate-400 mt-1">
                        Annual impact: {formatCurrency(opp.annual_savings, currency, locale)}/year
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
