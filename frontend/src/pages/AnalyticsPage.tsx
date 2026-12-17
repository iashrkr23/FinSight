import React, { useEffect, useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Check, FileDown, RefreshCw, ShieldAlert, TrendingUp, X } from "lucide-react";
import { apiDownloadFile, apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "../components/UI";
import type { AnomalyScanResponse, ForecastResponse } from "../types";
import { formatCurrency, formatCurrencyExact, formatDateShort, formatMonthLabel } from "../utils/format";

export const AnalyticsPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyScanResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [fc, an] = await Promise.all([
        apiFetch<ForecastResponse>("/ml/forecast"),
        apiFetch<AnomalyScanResponse>("/ml/anomalies"),
      ]);
      setForecast(fc);
      setAnomalies(an);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ML analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAnomalyAction = async (insightId: number, action: "confirm" | "dismiss") => {
    await apiFetch(`/ml/anomalies/${insightId}/action`, {
      method: "POST",
      body: JSON.stringify({ action }),
    });
    await loadData();
  };

  if (loading) return <LoadingState label="Running ML anomaly & forecasting models..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">ML Forecasting & Anomaly Intelligence</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Scikit-learn Isolation Forest outlier detection & walk-forward time-series expense forecasting
          </p>
        </div>
        <div className="flex items-center gap-2.5 self-start">
          <button
            onClick={() => apiDownloadFile("/reports/monthly-pdf", "finsight_monthly_report.pdf")}
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-semibold flex items-center gap-2"
          >
            <FileDown className="h-3.5 w-3.5 text-brand-500" /> Download PDF Report
          </button>
          <button
            onClick={loadData}
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-semibold flex items-center gap-2"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Re-run ML Pipeline
          </button>
        </div>
      </div>

      {/* Forecasting Section */}
      <section className="space-y-4">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-5 w-5 text-brand-500" />
          <h2 className="text-lg font-bold">Expense Forecasting Engine</h2>
        </div>

        {!forecast?.sufficient_data ? (
          <EmptyState
            icon={<TrendingUp className="h-6 w-6" />}
            title="Insufficient Historical Data for Forecasting"
            description={
              forecast?.message ||
              "At least 3 months of historical expenses are required before FinSight generates predictions."
            }
          />
        ) : (
          <>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <Card className="p-5">
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Predicted Expenses ({forecast.next_month})
                </p>
                <p className="text-2xl font-bold tabular-nums mt-1 text-brand-500">
                  {formatCurrency(forecast.predicted_next_month_expense, currency, locale)}
                </p>
                {forecast.confidence_interval_95 && (
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 tabular-nums">
                    95% CI: {formatCurrency(forecast.confidence_interval_95[0], currency, locale)} –{" "}
                    {formatCurrency(forecast.confidence_interval_95[1], currency, locale)}
                  </p>
                )}
              </Card>

              <Card className="p-5">
                <p className="text-xs text-slate-500 dark:text-slate-400">Expected Monthly Savings</p>
                <p className="text-2xl font-bold tabular-nums mt-1 text-emerald-500">
                  {formatCurrency(forecast.expected_monthly_savings, currency, locale)}
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Based on {formatCurrency(forecast.expected_monthly_income, currency, locale)} projected income
                </p>
              </Card>

              <Card className="p-5">
                <p className="text-xs text-slate-500 dark:text-slate-400">Selected Forecasting Model</p>
                <p className="text-lg font-bold mt-1">{forecast.selected_model}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Lowest walk-forward RMSE over {forecast.months_available} completed months
                </p>
              </Card>
            </div>

            <div className="grid lg:grid-cols-12 gap-6">
              <Card className="lg:col-span-8 p-6">
                <h3 className="font-bold text-base mb-1">Predicted vs Actual Expenses & 95% Confidence Interval</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">{forecast.message}</p>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart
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
                        dataKey="upper_bound"
                        name="Upper 95% CI"
                        stroke="none"
                        fill="#10b981"
                        fillOpacity={0.12}
                      />
                      <Line
                        type="monotone"
                        dataKey="actual_expense"
                        name="Actual Expense"
                        stroke="#6366f1"
                        strokeWidth={2.5}
                        dot={{ r: 4 }}
                      />
                      <Line
                        type="monotone"
                        dataKey="predicted_expense"
                        name="Predicted Expense"
                        stroke="#10b981"
                        strokeDasharray="5 5"
                        strokeWidth={2.5}
                        dot={{ r: 3 }}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="lg:col-span-4 p-6 space-y-4">
                <div>
                  <h3 className="font-bold text-base">Model Evaluation Metrics</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Walk-forward backtest error</p>
                </div>
                <div className="space-y-2.5">
                  {forecast.model_metrics.map((m) => (
                    <div
                      key={m.model_name}
                      className={`p-3 rounded-xl border ${
                        m.selected
                          ? "border-brand-500/40 bg-brand-500/10"
                          : "border-slate-200 dark:border-slate-800"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold">{m.model_name}</span>
                        {m.selected && <Badge variant="info">Selected</Badge>}
                      </div>
                      <div className="flex gap-4 text-xs text-slate-500 dark:text-slate-400 mt-1 tabular-nums">
                        <span>MAE: {formatCurrency(m.mae, currency, locale)}</span>
                        <span>RMSE: {formatCurrency(m.rmse, currency, locale)}</span>
                      </div>
                    </div>
                  ))}
                </div>

                <div className="pt-2 border-t border-slate-200 dark:border-slate-800">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                    3-Month Cashflow Projection
                  </h4>
                  <div className="space-y-2">
                    {forecast.predicted_cashflow_3m.map((c) => (
                      <div key={c.month} className="flex justify-between text-xs tabular-nums">
                        <span className="font-medium">{formatMonthLabel(c.month)}</span>
                        <span className="text-emerald-500 font-semibold">
                          +{formatCurrency(c.predicted_savings, currency, locale)} savings
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </Card>
            </div>

            {forecast.category_forecasts.length > 0 && (
              <Card className="p-6">
                <h3 className="font-bold text-base mb-4">Category-Wise Next Month Forecast</h3>
                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {forecast.category_forecasts.map((cf) => (
                    <div
                      key={cf.category_id}
                      className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold truncate">{cf.category_name}</span>
                        <Badge
                          variant={
                            cf.trend_direction === "increasing"
                              ? "warning"
                              : cf.trend_direction === "decreasing"
                              ? "success"
                              : "neutral"
                          }
                        >
                          {cf.trend_direction}
                        </Badge>
                      </div>
                      <p className="text-base font-bold tabular-nums">
                        {formatCurrency(cf.predicted_next_month, currency, locale)}
                      </p>
                      <p className="text-[11px] text-slate-500 tabular-nums">
                        Avg: {formatCurrency(cf.historical_avg, currency, locale)}
                      </p>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            {/* Forecast Accuracy Tracker */}
            {forecast.accuracy_tracker?.sufficient_data && (
              <Card className="p-6 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-base">Forecast Accuracy Tracker (Walk-Forward Backtest)</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Out-of-sample error history for {forecast.accuracy_tracker.selected_model} across{" "}
                      {forecast.accuracy_tracker.evaluated_months_count} month(s)
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <Badge variant="info">
                      MAE: {formatCurrency(forecast.accuracy_tracker.overall_mae, currency, locale)}
                    </Badge>
                    <Badge variant="info">
                      RMSE: {formatCurrency(forecast.accuracy_tracker.overall_rmse, currency, locale)}
                    </Badge>
                    <Badge variant="neutral">
                      MAPE: {forecast.accuracy_tracker.overall_mape_pct.toFixed(1)}%
                    </Badge>
                    <Badge variant="success">
                      95% CI Hit: {forecast.accuracy_tracker.ci_hit_rate_pct.toFixed(0)}%
                    </Badge>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 dark:bg-slate-800/50 text-slate-500 uppercase">
                      <tr>
                        <th className="px-3 py-2.5">Month</th>
                        <th className="px-3 py-2.5 text-right">Predicted</th>
                        <th className="px-3 py-2.5 text-right">Actual</th>
                        <th className="px-3 py-2.5 text-right">Error (Act - Pred)</th>
                        <th className="px-3 py-2.5 text-right">APE</th>
                        <th className="px-3 py-2.5 text-center">Within 95% CI</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200 dark:divide-slate-800 tabular-nums">
                      {forecast.accuracy_tracker.records.map((rec) => (
                        <tr key={rec.month}>
                          <td className="px-3 py-2 font-medium">{formatMonthLabel(rec.month)}</td>
                          <td className="px-3 py-2 text-right">
                            {formatCurrency(rec.predicted_expense, currency, locale)}
                          </td>
                          <td className="px-3 py-2 text-right font-semibold">
                            {formatCurrency(rec.actual_expense, currency, locale)}
                          </td>
                          <td
                            className={`px-3 py-2 text-right ${
                              rec.error > 0 ? "text-rose-500" : "text-emerald-500"
                            }`}
                          >
                            {rec.error >= 0 ? "+" : ""}
                            {formatCurrency(rec.error, currency, locale)}
                          </td>
                          <td className="px-3 py-2 text-right">{rec.ape_pct.toFixed(1)}%</td>
                          <td className="px-3 py-2 text-center">
                            <Badge variant={rec.within_ci ? "success" : "warning"}>
                              {rec.within_ci ? "Yes" : "Outside"}
                            </Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </>
        )}
      </section>

      {/* Anomaly Detection Section */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-amber-500" />
            <h2 className="text-lg font-bold">Spending Anomaly Detection</h2>
          </div>
          {anomalies && (
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Scanned {anomalies.scanned_transactions} expenses · {anomalies.anomalies_detected} active flags
            </span>
          )}
        </div>

        {!anomalies || anomalies.anomalies.length === 0 ? (
          <EmptyState
            icon={<ShieldAlert className="h-6 w-6" />}
            title="No Unusual Financial Activity Flagged"
            description={
              anomalies?.note || "Your spending matches historical category baselines."
            }
          />
        ) : (
          <div className="space-y-3">
            {anomalies.anomalies.map((item) => (
              <Card key={item.insight_id} className="p-5">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-base">{item.merchant}</span>
                      <Badge variant="neutral">{item.category_name}</Badge>
                      <Badge
                        variant={
                          item.status === "confirmed"
                            ? "success"
                            : item.status === "dismissed"
                            ? "neutral"
                            : item.severity === "critical"
                            ? "danger"
                            : "warning"
                        }
                      >
                        {item.status === "active" ? item.anomaly_kind.replace("_", " ") : item.status}
                      </Badge>
                      <span className="text-xs font-mono text-slate-500">
                        Score: {(item.anomaly_score * 100).toFixed(0)}/100
                      </span>
                    </div>
                    <p className="text-sm text-slate-600 dark:text-slate-300">{item.reason}</p>
                    <p className="text-xs text-slate-500">
                      {formatDateShort(item.transaction_at)} · {item.payment_method}
                      {item.multiplier ? ` · ${item.multiplier.toFixed(1)}x category median` : ""}
                    </p>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-lg font-bold tabular-nums">
                      {formatCurrencyExact(item.amount, currency, locale)}
                    </span>
                    {item.status === "active" && (
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => handleAnomalyAction(item.insight_id, "confirm")}
                          className="px-3 py-1.5 rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 hover:bg-emerald-500/25 text-xs font-semibold flex items-center gap-1"
                        >
                          <Check className="h-3.5 w-3.5" /> Confirm
                        </button>
                        <button
                          onClick={() => handleAnomalyAction(item.insight_id, "dismiss")}
                          className="px-3 py-1.5 rounded-xl bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs font-semibold flex items-center gap-1"
                        >
                          <X className="h-3.5 w-3.5" /> Dismiss
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
