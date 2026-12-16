import React, { useEffect, useState } from "react";
import { PiggyBank, Plus, Sliders, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, ErrorBanner, LoadingState } from "../components/UI";
import type { BudgetRecommendation, BudgetStatusItem, Category, WhatIfResponse } from "../types";
import { formatCurrency } from "../utils/format";

export const BudgetsPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7));
  const [budgets, setBudgets] = useState<BudgetStatusItem[]>([]);
  const [recommendations, setRecommendations] = useState<BudgetRecommendation[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add Budget Form
  const [newCatId, setNewCatId] = useState<number>(0);
  const [newLimit, setNewLimit] = useState<string>("");

  // What-If Simulator
  const [simCatId, setSimCatId] = useState<string>("");
  const [simPct, setSimPct] = useState<number>(20);
  const [simResult, setSimResult] = useState<WhatIfResponse | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [bRes, rRes, cRes] = await Promise.all([
        apiFetch<BudgetStatusItem[]>(`/budgets?month=${month}`),
        apiFetch<BudgetRecommendation[]>("/budgets/recommendations"),
        apiFetch<Category[]>("/categories"),
      ]);
      setBudgets(bRes);
      setRecommendations(rRes);
      const expCats = cRes.filter((c) => c.type === "expense");
      setCategories(expCats);
      if (expCats.length && !newCatId) setNewCatId(expCats[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load budgets");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [month]);

  const runSimulation = async (catIdStr: string, pct: number) => {
    const res = await apiFetch<WhatIfResponse>("/budgets/what-if", {
      method: "POST",
      body: JSON.stringify({
        category_id: catIdStr ? Number(catIdStr) : null,
        reduction_percent: pct,
      }),
    });
    setSimResult(res);
  };

  useEffect(() => {
    runSimulation(simCatId, simPct).catch(() => {});
  }, [simCatId, simPct]);

  const handleUpsert = async (categoryId: number, limitAmount: number, isRecommended = false) => {
    await apiFetch("/budgets", {
      method: "POST",
      body: JSON.stringify({ category_id: categoryId, month, limit_amount: limitAmount, is_recommended: isRecommended }),
    });
    setNewLimit("");
    await loadAll();
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/budgets/${id}`, { method: "DELETE" });
    await loadAll();
  };

  if (loading) return <LoadingState label="Loading budgets & simulator..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Smart Budgeting & What-If Simulator</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Category limits with 70% / 90% / 100% alert thresholds and historical spending recommendations
          </p>
        </div>
        <input
          type="month"
          value={month}
          onChange={(e) => setMonth(e.target.value)}
          className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm self-start"
        />
      </div>

      {/* Add Budget Form + What-If Simulator */}
      <div className="grid lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5 p-6 space-y-4">
          <div className="flex items-center gap-2 font-bold text-base">
            <PiggyBank className="h-5 w-5 text-brand-500" />
            <h2>Set Monthly Category Budget</h2>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (newCatId && Number(newLimit) > 0) {
                handleUpsert(newCatId, Number(newLimit), false);
              }
            }}
            className="space-y-3"
          >
            <div>
              <label className="block text-xs font-semibold mb-1">Expense Category</label>
              <select
                value={newCatId}
                onChange={(e) => setNewCatId(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Monthly Limit ({currency})</label>
              <input
                type="number"
                min="100"
                step="50"
                required
                value={newLimit}
                onChange={(e) => setNewLimit(e.target.value)}
                placeholder="e.g., 8500"
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
              />
            </div>
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold flex items-center justify-center gap-1.5"
            >
              <Plus className="h-4 w-4" /> Save Budget Limit
            </button>
          </form>
        </Card>

        <Card className="lg:col-span-7 p-6 space-y-4">
          <div className="flex items-center gap-2 font-bold text-base">
            <Sliders className="h-5 w-5 text-emerald-500" />
            <h2>What-If Savings Simulator</h2>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Example: &ldquo;What happens if I reduce Food spending by 20%?&rdquo;
          </p>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Category</label>
              <select
                value={simCatId}
                onChange={(e) => setSimCatId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              >
                <option value="">All Discretionary / Total Expenses</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <div className="flex justify-between text-xs font-semibold mb-1">
                <span>Spending Reduction</span>
                <span className="text-brand-500">{simPct}%</span>
              </div>
              <input
                type="range"
                min={5}
                max={60}
                step={5}
                value={simPct}
                onChange={(e) => setSimPct(Number(e.target.value))}
                className="w-full accent-brand-500 mt-2"
              />
            </div>
          </div>

          {simResult && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                <p className="text-[11px] text-slate-500">Current Spend</p>
                <p className="font-bold tabular-nums text-sm">
                  {formatCurrency(simResult.current_monthly_spending, currency, locale)}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60">
                <p className="text-[11px] text-slate-500">Revised Spend</p>
                <p className="font-bold tabular-nums text-sm">
                  {formatCurrency(simResult.revised_monthly_spending, currency, locale)}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
                <p className="text-[11px] text-emerald-600 dark:text-emerald-300">Monthly Savings</p>
                <p className="font-bold tabular-nums text-sm text-emerald-600 dark:text-emerald-400">
                  +{formatCurrency(simResult.expected_monthly_savings, currency, locale)}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20">
                <p className="text-[11px] text-emerald-600 dark:text-emerald-300">Annual Savings</p>
                <p className="font-bold tabular-nums text-sm text-emerald-600 dark:text-emerald-400">
                  +{formatCurrency(simResult.estimated_annual_savings, currency, locale)}
                </p>
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Active Budgets List */}
      <div className="space-y-3">
        <h2 className="text-lg font-bold">Active Budgets ({month})</h2>
        {budgets.length === 0 ? (
          <Card className="p-8 text-center text-sm text-slate-500">
            No budgets configured for {month}. Apply a smart recommendation below or create one above.
          </Card>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {budgets.map((b) => {
              const barColor =
                b.utilization_pct >= 100
                  ? "bg-rose-500"
                  : b.utilization_pct >= 90
                  ? "bg-amber-500"
                  : b.utilization_pct >= 70
                  ? "bg-yellow-500"
                  : "bg-emerald-500";
              return (
                <Card key={b.id} className="p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="h-3 w-3 rounded-full" style={{ backgroundColor: b.category_color }} />
                      <span className="font-bold">{b.category_name}</span>
                      {b.alert_level === "exceeded_100" && <Badge variant="danger">100%+ Exceeded</Badge>}
                      {b.alert_level === "high_90" && <Badge variant="warning">90%+ Critical</Badge>}
                      {b.alert_level === "warning_70" && <Badge variant="warning">70%+ Warning</Badge>}
                      {b.alert_level === "normal" && <Badge variant="success">Healthy</Badge>}
                    </div>
                    <button
                      onClick={() => handleDelete(b.id)}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500"
                      title="Delete budget"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="h-2.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${barColor}`}
                      style={{ width: `${Math.min(100, b.utilization_pct)}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                    <span>
                      Spent: <strong className="text-slate-900 dark:text-white">{formatCurrency(b.spent_amount, currency, locale)}</strong>
                    </span>
                    <span>
                      Limit: <strong className="text-slate-900 dark:text-white">{formatCurrency(b.limit_amount, currency, locale)}</strong> ({b.utilization_pct.toFixed(1)}%)
                    </span>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      {/* Smart Budget Recommendations */}
      {recommendations.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-brand-500" />
            <h2 className="text-lg font-bold">Historical Spending-Based Budget Recommendations</h2>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {recommendations.map((rec) => (
              <Card key={rec.category_id} className="p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{rec.category_name}</span>
                    <span className="font-bold text-brand-500 tabular-nums">
                      {formatCurrency(rec.recommended_limit, currency, locale)}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{rec.rationale}</p>
                </div>
                <button
                  onClick={() => handleUpsert(rec.category_id, rec.recommended_limit, true)}
                  className="w-full py-1.5 rounded-xl border border-brand-500/30 bg-brand-500/10 hover:bg-brand-500/20 text-brand-600 dark:text-brand-300 text-xs font-semibold transition"
                >
                  Apply for {month}
                </button>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
