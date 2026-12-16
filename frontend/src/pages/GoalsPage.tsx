import React, { useEffect, useState } from "react";
import { AlertTriangle, Plus, Target, Trash2, X } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "../components/UI";
import type { SavingsGoal } from "../types";
import { formatCurrency } from "../utils/format";

export const GoalsPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [goals, setGoals] = useState<SavingsGoal[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Create modal
  const [modalOpen, setModalOpen] = useState(false);
  const [name, setName] = useState("");
  const [targetAmount, setTargetAmount] = useState("");
  const [currentAmount, setCurrentAmount] = useState("0");
  const [targetDate, setTargetDate] = useState("");
  const [priority, setPriority] = useState<"low" | "medium" | "high">("medium");
  const [notes, setNotes] = useState("");

  // Contribution prompt
  const [contribGoal, setContribGoal] = useState<SavingsGoal | null>(null);
  const [contribAmt, setContribAmt] = useState("");

  const loadGoals = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<SavingsGoal[]>("/goals");
      setGoals(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load savings goals");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGoals();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/goals", {
      method: "POST",
      body: JSON.stringify({
        name,
        target_amount: Number(targetAmount),
        current_amount: Number(currentAmount || 0),
        target_date: targetDate,
        priority,
        notes: notes || null,
      }),
    });
    setModalOpen(false);
    setName("");
    setTargetAmount("");
    setCurrentAmount("0");
    setTargetDate("");
    setNotes("");
    await loadGoals();
  };

  const handleContribute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contribGoal) return;
    await apiFetch(`/goals/${contribGoal.id}/contribute`, {
      method: "POST",
      body: JSON.stringify({ amount: Number(contribAmt) }),
    });
    setContribGoal(null);
    setContribAmt("");
    await loadGoals();
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this savings goal?")) return;
    await apiFetch(`/goals/${id}`, { method: "DELETE" });
    await loadGoals();
  };

  if (loading) return <LoadingState label="Evaluating savings goal feasibility..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadGoals} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Savings Goals & Feasibility</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track milestones with real monthly surplus-backed contribution targets and completion estimates
          </p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-1.5 self-start"
        >
          <Plus className="h-4 w-4" /> New Savings Goal
        </button>
      </div>

      {goals.length === 0 ? (
        <EmptyState
          icon={<Target className="h-6 w-6" />}
          title="No savings goals yet"
          description="Set a goal like an emergency fund, laptop purchase, or vacation and FinSight will track its feasibility against your cashflow."
          action={
            <button
              onClick={() => setModalOpen(true)}
              className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold"
            >
              Create First Goal
            </button>
          }
        />
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {goals.map((g) => {
            const badgeVariant =
              g.feasibility_status === "completed" || g.feasibility_status === "on_track"
                ? "success"
                : g.feasibility_status === "tight"
                ? "warning"
                : "danger";
            return (
              <Card key={g.id} className="p-5 flex flex-col justify-between gap-4">
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-base">{g.name}</h3>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        Target: {g.target_date} · Priority: {g.priority}
                      </p>
                    </div>
                    <Badge variant={badgeVariant}>{g.feasibility_status.replace("_", " ")}</Badge>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex justify-between text-xs font-semibold tabular-nums">
                      <span>{formatCurrency(g.current_amount, currency, locale)} saved</span>
                      <span>{formatCurrency(g.target_amount, currency, locale)}</span>
                    </div>
                    <div className="h-2.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-brand-500 to-emerald-500 transition-all"
                        style={{ width: `${g.progress_pct}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-slate-500 tabular-nums">
                      {g.progress_pct.toFixed(1)}% complete · Remaining:{" "}
                      {formatCurrency(g.remaining_amount, currency, locale)}
                    </p>
                  </div>

                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs space-y-1">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Recommended / mo:</span>
                      <span className="font-bold tabular-nums">
                        {formatCurrency(g.recommended_monthly_contribution, currency, locale)}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Est. Completion:</span>
                      <span className="font-semibold">{g.estimated_completion_date || "Insufficient surplus"}</span>
                    </div>
                  </div>

                  {g.warning_message && (
                    <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs text-amber-700 dark:text-amber-300">
                      <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                      <span>{g.warning_message}</span>
                    </div>
                  )}
                </div>

                <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800">
                  <button
                    onClick={() => {
                      setContribGoal(g);
                      setContribAmt(String(Math.round(g.recommended_monthly_contribution || 5000)));
                    }}
                    disabled={g.status === "completed"}
                    className="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 disabled:opacity-40 text-white text-xs font-semibold"
                  >
                    + Add Contribution
                  </button>
                  <button
                    onClick={() => handleDelete(g.id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500"
                    title="Delete goal"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Create Goal Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold">New Savings Goal</h2>
              <button onClick={() => setModalOpen(false)}>
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Goal Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., Emergency Fund, MacBook Pro"
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Target Amount</label>
                  <input
                    type="number"
                    min="100"
                    required
                    value={targetAmount}
                    onChange={(e) => setTargetAmount(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Saved So Far</label>
                  <input
                    type="number"
                    min="0"
                    value={currentAmount}
                    onChange={(e) => setCurrentAmount(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Target Date</label>
                  <input
                    type="date"
                    required
                    value={targetDate}
                    onChange={(e) => setTargetDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Priority</label>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as "low" | "medium" | "high")}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                  >
                    <option value="high">High</option>
                    <option value="medium">Medium</option>
                    <option value="low">Low</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold"
                >
                  Create Goal
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Contribution Modal */}
      {contribGoal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xl">
            <h2 className="text-base font-bold mb-1">Contribute to {contribGoal.name}</h2>
            <p className="text-xs text-slate-500 mb-4">
              Remaining: {formatCurrency(contribGoal.remaining_amount, currency, locale)}
            </p>
            <form onSubmit={handleContribute} className="space-y-4">
              <input
                type="number"
                min="1"
                step="1"
                required
                value={contribAmt}
                onChange={(e) => setContribAmt(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setContribGoal(null)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
                >
                  Save Contribution
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
