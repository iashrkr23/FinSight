import React, { useEffect, useRef, useState } from "react";
import {
  Download,
  Edit2,
  GitFork,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, EmptyState, ErrorBanner, LoadingState } from "../components/UI";
import type { Category, CategorySuggestResponse, Transaction, TransactionListResponse } from "../types";
import { formatCurrencyExact, formatDateShort } from "../utils/format";

export const TransactionsPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [data, setData] = useState<TransactionListResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters & pagination
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("");
  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [sortBy, setSortBy] = useState("transaction_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  // Add/Edit Modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<Transaction | null>(null);
  const [formType, setFormType] = useState<"expense" | "income">("expense");
  const [formAmount, setFormAmount] = useState("");
  const [formCategoryId, setFormCategoryId] = useState<number>(0);
  const [formMerchant, setFormMerchant] = useState("");
  const [formDate, setFormDate] = useState(new Date().toISOString().slice(0, 16));
  const [formMethod, setFormMethod] = useState("UPI");
  const [formNotes, setFormNotes] = useState("");
  const [formRecurring, setFormRecurring] = useState(false);
  const [saving, setSaving] = useState(false);
  const [suggestion, setSuggestion] = useState<CategorySuggestResponse | null>(null);
  const [manualCategoryOverride, setManualCategoryOverride] = useState(false);

  // Split Modal
  const [splitTx, setSplitTx] = useState<Transaction | null>(null);
  const [splitRows, setSplitRows] = useState<Array<{ category_id: number; amount: string; notes: string }>>([]);
  const [splitError, setSplitError] = useState<string | null>(null);
  const [savingSplit, setSavingSplit] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: "12",
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      if (search.trim()) params.set("search", search.trim());
      if (typeFilter) params.set("type", typeFilter);
      if (categoryFilter) params.set("category_id", categoryFilter);

      const [txRes, catRes] = await Promise.all([
        apiFetch<TransactionListResponse>(`/transactions?${params.toString()}`),
        apiFetch<Category[]>("/categories"),
      ]);
      setData(txRes);
      setCategories(catRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load transactions");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, [page, sortBy, sortDir, typeFilter, categoryFilter]);

  // Smart category suggestion as user types merchant in Add modal
  useEffect(() => {
    if (!modalOpen || editingTx || manualCategoryOverride) return;
    const trimmed = formMerchant.trim();
    if (trimmed.length < 2) {
      setSuggestion(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<CategorySuggestResponse>("/categories/suggest", {
          method: "POST",
          body: JSON.stringify({ merchant: trimmed, description: formNotes || null, type: formType }),
        });
        setSuggestion(res);
        if (res.category_id) {
          setFormCategoryId(res.category_id);
        }
      } catch {
        // ignore suggestion errors
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [formMerchant, formType, modalOpen, editingTx, manualCategoryOverride]);

  const openAddModal = () => {
    setEditingTx(null);
    setFormType("expense");
    setFormAmount("");
    const firstExp = categories.find((c) => c.type === "expense");
    setFormCategoryId(firstExp?.id || 0);
    setFormMerchant("");
    setFormDate(new Date().toISOString().slice(0, 16));
    setFormMethod("UPI");
    setFormNotes("");
    setFormRecurring(false);
    setSuggestion(null);
    setManualCategoryOverride(false);
    setModalOpen(true);
  };

  const openEditModal = (tx: Transaction) => {
    setEditingTx(tx);
    setFormType(tx.type);
    setFormAmount(String(tx.amount));
    setFormCategoryId(tx.category_id);
    setFormMerchant(tx.merchant);
    setFormDate(tx.transaction_at.slice(0, 16));
    setFormMethod(tx.payment_method);
    setFormNotes(tx.notes || "");
    setFormRecurring(tx.is_recurring);
    setSuggestion(null);
    setManualCategoryOverride(true);
    setModalOpen(true);
  };

  const openSplitModal = (tx: Transaction) => {
    setSplitTx(tx);
    setSplitError(null);
    const matchingCats = categories.filter((c) => c.type === tx.type);
    if (tx.splits && tx.splits.length >= 2) {
      setSplitRows(
        tx.splits.map((s) => ({
          category_id: s.category_id,
          amount: s.amount.toFixed(2),
          notes: s.notes || "",
        }))
      );
    } else {
      const half = Math.floor((tx.amount / 2) * 100) / 100;
      const rem = Math.round((tx.amount - half) * 100) / 100;
      const secondCat = matchingCats.find((c) => c.id !== tx.category_id) || matchingCats[0];
      setSplitRows([
        { category_id: tx.category_id, amount: half.toFixed(2), notes: "" },
        { category_id: secondCat?.id || tx.category_id, amount: rem.toFixed(2), notes: "" },
      ]);
    }
  };

  const handleSaveSplits = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!splitTx) return;
    setSavingSplit(true);
    setSplitError(null);
    try {
      await apiFetch(`/transactions/${splitTx.id}/splits`, {
        method: "POST",
        body: JSON.stringify({
          splits: splitRows.map((r) => ({
            category_id: Number(r.category_id),
            amount: Number(r.amount),
            notes: r.notes || null,
          })),
        }),
      });
      setSplitTx(null);
      await fetchAll();
    } catch (err) {
      setSplitError(err instanceof Error ? err.message : "Failed to save splits");
    } finally {
      setSavingSplit(false);
    }
  };

  const handleClearSplits = async () => {
    if (!splitTx) return;
    setSavingSplit(true);
    try {
      await apiFetch(`/transactions/${splitTx.id}/splits`, { method: "DELETE" });
      setSplitTx(null);
      await fetchAll();
    } catch (err) {
      setSplitError(err instanceof Error ? err.message : "Failed to clear splits");
    } finally {
      setSavingSplit(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload = {
        amount: Number(formAmount),
        type: formType,
        category_id: Number(formCategoryId),
        merchant: formMerchant,
        transaction_at: new Date(formDate).toISOString(),
        payment_method: formMethod,
        notes: formNotes || null,
        is_recurring: formRecurring,
      };
      if (editingTx) {
        await apiFetch(`/transactions/${editingTx.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
      } else {
        await apiFetch("/transactions", {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      setModalOpen(false);
      await fetchAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save transaction");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this transaction?")) return;
    await apiFetch(`/transactions/${id}`, { method: "DELETE" });
    await fetchAll();
  };

  const handleExportCSV = async () => {
    const csv = await apiFetch<string>("/transactions/export");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "finsight_transactions.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportCSV = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await apiFetch<{ imported_count: number; skipped_count: number }>("/transactions/import", {
        method: "POST",
        body: form,
      });
      setNotice(`Imported ${res.imported_count} transaction(s), skipped ${res.skipped_count}.`);
      await fetchAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV import failed");
    } finally {
      e.target.value = "";
    }
  };

  const filteredCatsForModal = categories.filter((c) => c.type === formType);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Transactions</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track, search, import, and export your complete INR cashflow ledger
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <input ref={fileInputRef} type="file" accept=".csv" onChange={handleImportCSV} className="hidden" />
          <button
            onClick={() => fileInputRef.current?.click()}
            className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-semibold flex items-center gap-1.5 transition"
          >
            <Upload className="h-3.5 w-3.5" /> Import CSV
          </button>
          <button
            onClick={handleExportCSV}
            className="px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-semibold flex items-center gap-1.5 transition"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
          <button
            onClick={openAddModal}
            className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-1.5 transition"
          >
            <Plus className="h-4 w-4" /> Add Transaction
          </button>
        </div>
      </div>

      {notice && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-700 dark:text-emerald-300 flex justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice(null)} className="text-xs font-semibold">Dismiss</button>
        </div>
      )}
      {error && <ErrorBanner message={error} onRetry={fetchAll} />}

      {/* Summary Strip */}
      {data && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Card className="p-4">
            <p className="text-xs text-slate-500 dark:text-slate-400">Filtered Income</p>
            <p className="text-lg font-bold tabular-nums text-emerald-600 dark:text-emerald-400">
              {formatCurrencyExact(data.summary.total_income, currency, locale)}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500 dark:text-slate-400">Filtered Expenses</p>
            <p className="text-lg font-bold tabular-nums text-rose-600 dark:text-rose-400">
              {formatCurrencyExact(data.summary.total_expenses, currency, locale)}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500 dark:text-slate-400">Net Savings</p>
            <p className="text-lg font-bold tabular-nums">
              {formatCurrencyExact(data.summary.net_savings, currency, locale)}
            </p>
          </Card>
          <Card className="p-4">
            <p className="text-xs text-slate-500 dark:text-slate-400">Savings Rate</p>
            <p className="text-lg font-bold tabular-nums">{data.summary.savings_rate.toFixed(1)}%</p>
          </Card>
        </div>
      )}

      {/* Search & Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="lg:col-span-2 flex items-center gap-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950">
            <Search className="h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && (setPage(1), fetchAll())}
              placeholder="Search merchant or notes (press Enter)..."
              className="w-full bg-transparent text-sm focus:outline-none"
            />
          </div>
          <select
            value={typeFilter}
            onChange={(e) => {
              setTypeFilter(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-sm"
          >
            <option value="">All Types</option>
            <option value="expense">Expenses</option>
            <option value="income">Income</option>
          </select>
          <select
            value={categoryFilter}
            onChange={(e) => {
              setCategoryFilter(e.target.value);
              setPage(1);
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-sm"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.type})
              </option>
            ))}
          </select>
          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [sb, sd] = e.target.value.split(":");
              setSortBy(sb);
              setSortDir(sd as "asc" | "desc");
            }}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-sm"
          >
            <option value="transaction_at:desc">Newest First</option>
            <option value="transaction_at:asc">Oldest First</option>
            <option value="amount:desc">Highest Amount</option>
            <option value="amount:asc">Lowest Amount</option>
          </select>
        </div>
      </Card>

      {/* Table */}
      {loading ? (
        <LoadingState label="Loading transactions..." />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          icon={<Search className="h-6 w-6" />}
          title="No matching transactions"
          description="Try clearing filters or add a new transaction."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/50 text-xs uppercase text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Merchant</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Method</th>
                  <th className="px-4 py-3 text-right">Amount</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {data.items.map((tx) => (
                  <tr key={tx.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition">
                    <td className="px-4 py-3 whitespace-nowrap text-slate-500 dark:text-slate-400">
                      {formatDateShort(tx.transaction_at)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900 dark:text-white flex items-center gap-2">
                        <span>{tx.merchant}</span>
                        {tx.is_recurring && <Badge variant="info">Recurring</Badge>}
                        {tx.is_split && <Badge variant="warning">Split ({tx.splits?.length || 2})</Badge>}
                      </div>
                      {tx.notes && <p className="text-xs text-slate-500 truncate max-w-xs">{tx.notes}</p>}
                    </td>
                    <td className="px-4 py-3">
                      {tx.is_split && tx.splits && tx.splits.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {tx.splits.map((sp) => (
                            <span
                              key={sp.id}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-[11px] font-medium"
                            >
                              <span
                                className="h-1.5 w-1.5 rounded-full"
                                style={{ backgroundColor: sp.category_color || "#6366f1" }}
                              />
                              {sp.category_name}: {formatCurrencyExact(sp.amount, currency, locale)}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 text-xs font-medium">
                          <span
                            className="h-2 w-2 rounded-full"
                            style={{ backgroundColor: tx.category_color || "#6366f1" }}
                          />
                          {tx.category_name}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600 dark:text-slate-300">{tx.payment_method}</td>
                    <td
                      className={`px-4 py-3 text-right font-semibold tabular-nums whitespace-nowrap ${
                        tx.type === "income"
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-slate-900 dark:text-slate-100"
                      }`}
                    >
                      {tx.type === "income" ? "+" : "-"}
                      {formatCurrencyExact(tx.amount, currency, locale)}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <button
                        onClick={() => openSplitModal(tx)}
                        className="p-1.5 rounded-lg text-slate-500 hover:text-amber-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                        title="Split across categories"
                      >
                        <GitFork className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => openEditModal(tx)}
                        className="p-1.5 rounded-lg text-slate-500 hover:text-brand-500 hover:bg-slate-100 dark:hover:bg-slate-800 ml-1"
                        title="Edit"
                      >
                        <Edit2 className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(tx.id)}
                        className="p-1.5 rounded-lg text-slate-500 hover:text-rose-500 hover:bg-slate-100 dark:hover:bg-slate-800 ml-1"
                        title="Delete"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
            <span>
              Page {data.page} of {data.total_pages} ({data.total} total)
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </Card>
      )}

      {/* Add/Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold">{editingTx ? "Edit Transaction" : "Add Transaction"}</h2>
              <button onClick={() => setModalOpen(false)} className="p-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setFormType("expense");
                    const first = categories.find((c) => c.type === "expense");
                    if (first) setFormCategoryId(first.id);
                  }}
                  className={`py-2 rounded-xl text-sm font-semibold border ${
                    formType === "expense"
                      ? "bg-rose-500/15 border-rose-500/40 text-rose-500"
                      : "border-slate-200 dark:border-slate-800 text-slate-500"
                  }`}
                >
                  Expense
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setFormType("income");
                    const first = categories.find((c) => c.type === "income");
                    if (first) setFormCategoryId(first.id);
                  }}
                  className={`py-2 rounded-xl text-sm font-semibold border ${
                    formType === "income"
                      ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-500"
                      : "border-slate-200 dark:border-slate-800 text-slate-500"
                  }`}
                >
                  Income
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Amount</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={formAmount}
                    onChange={(e) => setFormAmount(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Category</label>
                  <select
                    required
                    value={formCategoryId}
                    onChange={(e) => {
                      setFormCategoryId(Number(e.target.value));
                      setManualCategoryOverride(true);
                    }}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                  >
                    {filteredCatsForModal.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                  {suggestion && suggestion.category_name && !editingTx && (
                    <p className="text-[11px] text-brand-500 flex items-center gap-1 mt-1">
                      <Sparkles className="h-3 w-3" />
                      Suggested: {suggestion.category_name} ({Math.round(suggestion.confidence * 100)}% ·{" "}
                      {suggestion.source.replace("_", " ")})
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Merchant / Description</label>
                <input
                  type="text"
                  required
                  value={formMerchant}
                  onChange={(e) => setFormMerchant(e.target.value)}
                  placeholder="e.g., Swiggy, Uber India, Salary"
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Date & Time</label>
                  <input
                    type="datetime-local"
                    required
                    value={formDate}
                    onChange={(e) => setFormDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Payment Method</label>
                  <select
                    value={formMethod}
                    onChange={(e) => setFormMethod(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                  >
                    <option value="UPI">UPI</option>
                    <option value="Credit Card">Credit Card</option>
                    <option value="Debit Card">Debit Card</option>
                    <option value="NetBanking">NetBanking</option>
                    <option value="Bank Transfer">Bank Transfer</option>
                    <option value="Cash">Cash</option>
                    <option value="Wallet">Wallet</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1">Notes (Optional)</label>
                <input
                  type="text"
                  value={formNotes}
                  onChange={(e) => setFormNotes(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                />
              </div>

              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={formRecurring}
                  onChange={(e) => setFormRecurring(e.target.checked)}
                  className="rounded"
                />
                <span>Recurring transaction</span>
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 text-sm font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold"
                >
                  {saving ? "Saving..." : "Save"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Split Transaction Modal */}
      {splitTx && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-lg font-bold flex items-center gap-2">
                  <GitFork className="h-4 w-4 text-brand-500" /> Split Transaction
                </h2>
                <p className="text-xs text-slate-500">
                  {splitTx.merchant} · Total:{" "}
                  <strong className="text-slate-900 dark:text-white">
                    {formatCurrencyExact(splitTx.amount, currency, locale)}
                  </strong>
                </p>
              </div>
              <button onClick={() => setSplitTx(null)} className="p-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="h-5 w-5" />
              </button>
            </div>

            {splitError && <ErrorBanner message={splitError} />}

            <form onSubmit={handleSaveSplits} className="space-y-3">
              {splitRows.map((row, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                  <select
                    value={row.category_id}
                    onChange={(e) => {
                      const next = [...splitRows];
                      next[idx].category_id = Number(e.target.value);
                      setSplitRows(next);
                    }}
                    className="col-span-5 px-2.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-xs"
                  >
                    {categories
                      .filter((c) => c.type === splitTx.type)
                      .map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                  </select>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={row.amount}
                    onChange={(e) => {
                      const next = [...splitRows];
                      next[idx].amount = e.target.value;
                      setSplitRows(next);
                    }}
                    className="col-span-3 px-2.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs tabular-nums"
                  />
                  <input
                    type="text"
                    placeholder="Note"
                    value={row.notes}
                    onChange={(e) => {
                      const next = [...splitRows];
                      next[idx].notes = e.target.value;
                      setSplitRows(next);
                    }}
                    className="col-span-3 px-2.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-xs"
                  />
                  <button
                    type="button"
                    disabled={splitRows.length <= 2}
                    onClick={() => setSplitRows(splitRows.filter((_, i) => i !== idx))}
                    className="col-span-1 p-1.5 text-slate-400 hover:text-rose-500 disabled:opacity-30"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}

              {(() => {
                const allocatedCents = splitRows.reduce((acc, r) => acc + Math.round((Number(r.amount) || 0) * 100), 0);
                const totalCents = Math.round(splitTx.amount * 100);
                const diffCents = totalCents - allocatedCents;
                return (
                  <div className="flex items-center justify-between text-xs pt-1">
                    <button
                      type="button"
                      onClick={() =>
                        setSplitRows([
                          ...splitRows,
                          {
                            category_id: categories.find((c) => c.type === splitTx.type)?.id || splitTx.category_id,
                            amount: Math.max(0, diffCents / 100).toFixed(2),
                            notes: "",
                          },
                        ])
                      }
                      className="text-brand-500 font-semibold hover:underline"
                    >
                      + Add split line
                    </button>
                    <span className={diffCents === 0 ? "text-emerald-500 font-semibold" : "text-amber-500 font-semibold"}>
                      {diffCents === 0
                        ? "Balanced (0.00 remaining)"
                        : `${(diffCents / 100).toFixed(2)} remaining to match total`}
                    </span>
                  </div>
                );
              })()}

              <div className="flex items-center justify-between pt-3 border-t border-slate-200 dark:border-slate-800">
                {splitTx.is_split ? (
                  <button
                    type="button"
                    onClick={handleClearSplits}
                    disabled={savingSplit}
                    className="px-3 py-2 rounded-xl text-xs font-semibold text-rose-500 hover:bg-rose-500/10"
                  >
                    Clear Splits
                  </button>
                ) : (
                  <span />
                )}
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setSplitTx(null)}
                    className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 text-xs font-medium"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={savingSplit}
                    className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold"
                  >
                    {savingSplit ? "Saving..." : "Save Splits"}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
