import React, { useEffect, useState } from "react";
import { CheckCircle2, FileImage, Loader2, ReceiptText, Upload } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Badge, Card, ErrorBanner } from "../components/UI";
import type { Category, ReceiptScanResponse } from "../types";
import { formatCurrencyExact } from "../utils/format";

export const ReceiptScannerPage: React.FC = () => {
  const { preferences } = useAuth();
  const currency = preferences?.currency || "INR";
  const locale = preferences?.locale || "en-IN";

  const [categories, setCategories] = useState<Category[]>([]);
  const [history, setHistory] = useState<ReceiptScanResponse[]>([]);
  const [scanning, setScanning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  // Active verification state
  const [activeScan, setActiveScan] = useState<ReceiptScanResponse | null>(null);
  const [merchant, setMerchant] = useState("");
  const [amount, setAmount] = useState("");
  const [txDate, setTxDate] = useState("");
  const [categoryId, setCategoryId] = useState<number>(0);
  const [paymentMethod, setPaymentMethod] = useState("UPI");

  const loadHistory = async () => {
    try {
      const [cats, recs] = await Promise.all([
        apiFetch<Category[]>("/categories"),
        apiFetch<ReceiptScanResponse[]>("/receipts"),
      ]);
      setCategories(cats.filter((c) => c.type === "expense"));
      setHistory(recs);
    } catch {
      // ignore initial
    }
  };

  useEffect(() => {
    loadHistory();
  }, []);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setSuccessMsg(null);
    setPreviewUrl(URL.createObjectURL(file));
    setScanning(true);

    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch<ReceiptScanResponse>("/receipts/scan", {
        method: "POST",
        body: form,
      });
      setActiveScan(res);
      setMerchant(res.extracted_merchant || "");
      setAmount(res.extracted_total ? String(res.extracted_total) : "");
      setTxDate(res.extracted_date || new Date().toISOString().slice(0, 10));
      setCategoryId(res.suggested_category_id || categories[0]?.id || 0);
      await loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "OCR failed on uploaded receipt");
    } finally {
      setScanning(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeScan) return;
    setSaving(true);
    setError(null);
    try {
      await apiFetch(`/receipts/${activeScan.id}/confirm`, {
        method: "POST",
        body: JSON.stringify({
          merchant,
          amount: Number(amount),
          category_id: Number(categoryId),
          transaction_at: new Date(`${txDate}T12:00:00Z`).toISOString(),
          payment_method: paymentMethod,
          notes: `OCR (${activeScan.ocr_engine}) · ${activeScan.extracted_items.length} item(s) parsed`,
        }),
      });
      setSuccessMsg(`Saved transaction for ${merchant} (${formatCurrencyExact(Number(amount), currency, locale)})!`);
      setActiveScan(null);
      await loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save transaction");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Intelligent Receipt Scanner (OCR)</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload Indian retail or dining receipts (PNG/JPG/WEBP) to extract merchant, date, line items, and totals for review
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {successMsg && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-600 dark:text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4" />
          <span>{successMsg}</span>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Upload Zone */}
        <Card className="lg:col-span-5 p-6 space-y-4">
          <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-2xl p-8 cursor-pointer hover:border-brand-500 transition text-center">
            {scanning ? (
              <>
                <Loader2 className="h-8 w-8 animate-spin text-brand-500 mb-3" />
                <p className="text-sm font-semibold">Running local OCR extraction...</p>
              </>
            ) : (
              <>
                <Upload className="h-8 w-8 text-brand-500 mb-3" />
                <p className="text-sm font-semibold">Click to upload a receipt image</p>
                <p className="text-xs text-slate-500 mt-1">Supports PNG, JPG, JPEG, WEBP up to 10 MB</p>
              </>
            )}
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={handleFileChange} className="hidden" />
          </label>

          {previewUrl && (
            <div className="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 max-h-64 flex items-center justify-center bg-slate-100 dark:bg-slate-950">
              <img src={previewUrl} alt="Receipt preview" className="max-h-64 object-contain" />
            </div>
          )}
        </Card>

        {/* Verification Form */}
        <Card className="lg:col-span-7 p-6">
          {!activeScan ? (
            <div className="h-full flex flex-col items-center justify-center text-center py-12 text-slate-500">
              <FileImage className="h-10 w-10 mb-3 opacity-50" />
              <p className="text-sm font-medium">Upload a receipt on the left to inspect extracted fields</p>
            </div>
          ) : (
            <form onSubmit={handleConfirm} className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-base flex items-center gap-2">
                  <ReceiptText className="h-5 w-5 text-brand-500" /> Verify Extracted Details
                </h2>
                <Badge variant="info">
                  {activeScan.ocr_engine} · {(activeScan.confidence * 100).toFixed(0)}% conf
                </Badge>
              </div>

              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Merchant</label>
                  <input
                    type="text"
                    required
                    value={merchant}
                    onChange={(e) => setMerchant(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Total Amount</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
              </div>

              <div className="grid sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Transaction Date</label>
                  <input
                    type="date"
                    required
                    value={txDate}
                    onChange={(e) => setTxDate(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Suggested Category</label>
                  <select
                    value={categoryId}
                    onChange={(e) => setCategoryId(Number(e.target.value))}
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
                  <label className="block text-xs font-semibold mb-1">Payment Method</label>
                  <select
                    value={paymentMethod}
                    onChange={(e) => setPaymentMethod(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                  >
                    <option value="UPI">UPI</option>
                    <option value="Credit Card">Credit Card</option>
                    <option value="Debit Card">Debit Card</option>
                    <option value="Cash">Cash</option>
                  </select>
                </div>
              </div>

              {activeScan.extracted_items.length > 0 && (
                <div className="rounded-xl bg-slate-50 dark:bg-slate-800/50 p-3">
                  <p className="text-xs font-semibold mb-1.5">Extracted Line Items</p>
                  <div className="space-y-1 max-h-28 overflow-y-auto text-xs">
                    {activeScan.extracted_items.map((it, idx) => (
                      <div key={idx} className="flex justify-between">
                        <span>
                          {it.name} {it.quantity && it.quantity > 1 ? `×${it.quantity}` : ""}
                        </span>
                        <span className="font-mono">
                          {it.price != null ? formatCurrencyExact(it.price, currency, locale) : "—"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeScan.raw_text && (
                <details className="text-xs">
                  <summary className="cursor-pointer text-slate-500 font-medium">View raw OCR text</summary>
                  <pre className="mt-2 p-3 rounded-xl bg-slate-100 dark:bg-slate-950 whitespace-pre-wrap font-mono text-[11px]">
                    {activeScan.raw_text}
                  </pre>
                </details>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setActiveScan(null)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 text-sm"
                >
                  Discard
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
                >
                  {saving ? "Saving..." : "Confirm & Save Transaction"}
                </button>
              </div>
            </form>
          )}
        </Card>
      </div>

      {/* Recent Scans */}
      {history.length > 0 && (
        <Card className="p-5 space-y-3">
          <h2 className="font-bold text-base">Recent Receipt Scans</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {history.slice(0, 6).map((r) => (
              <div key={r.id} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                <div className="flex justify-between font-semibold">
                  <span className="truncate">{r.extracted_merchant || r.filename}</span>
                  <Badge variant={r.status === "saved" ? "success" : "neutral"}>{r.status}</Badge>
                </div>
                <p className="text-slate-500">
                  Total: {r.extracted_total != null ? formatCurrencyExact(r.extracted_total, currency, locale) : "N/A"} ·{" "}
                  {r.suggested_category}
                </p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
};
