import React, { useState } from "react";
import { Check, KeyRound, Settings, User as UserIcon } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Card } from "../components/UI";
import type { UserPreferences } from "../types";

export const SettingsPage: React.FC = () => {
  const { user, preferences, theme, setTheme, refreshUserAndPrefs, updateLocalPrefs } = useAuth();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [currency, setCurrency] = useState<"INR" | "USD" | "EUR" | "GBP">(preferences?.currency || "INR");
  const [incomeTarget, setIncomeTarget] = useState(
    preferences?.monthly_income_target != null ? String(preferences.monthly_income_target) : ""
  );
  const [alert70, setAlert70] = useState(preferences?.alert_threshold_70 ?? true);
  const [alert90, setAlert90] = useState(preferences?.alert_threshold_90 ?? true);
  const [alert100, setAlert100] = useState(preferences?.alert_threshold_100 ?? true);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const saveProfileAndPrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErrMsg(null);
    try {
      await apiFetch("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName }),
      });
      const updated = await apiFetch<UserPreferences>("/preferences", {
        method: "PATCH",
        body: JSON.stringify({
          currency,
          monthly_income_target: incomeTarget ? Number(incomeTarget) : null,
          theme,
          alert_threshold_70: alert70,
          alert_threshold_90: alert90,
          alert_threshold_100: alert100,
        }),
      });
      updateLocalPrefs(updated);
      await refreshUserAndPrefs();
      setMsg("Profile and financial preferences saved.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to save settings");
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErrMsg(null);
    try {
      await apiFetch("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setMsg("Password updated successfully.");
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Failed to update password");
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
          <Settings className="h-6 w-6 text-brand-500" /> Profile & Settings
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your personal identity, currency formatting, theme, and budget alert thresholds
        </p>
      </div>

      {msg && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-600 dark:text-emerald-300 flex items-center gap-2">
          <Check className="h-4 w-4" /> {msg}
        </div>
      )}
      {errMsg && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-600 dark:text-rose-300">
          {errMsg}
        </div>
      )}

      <Card className="p-6">
        <div className="flex items-center gap-2 font-bold text-base mb-4">
          <UserIcon className="h-4 w-4 text-brand-500" />
          <h2>Profile & Currency Preferences</h2>
        </div>
        <form onSubmit={saveProfileAndPrefs} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Email (Read-Only)</label>
              <input
                type="email"
                disabled
                value={user?.email || ""}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-800/50 text-sm opacity-75"
              />
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Preferred Currency</label>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value as "INR" | "USD" | "EUR" | "GBP")}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              >
                <option value="INR">INR (₹) — Indian Rupee</option>
                <option value="USD">USD ($) — US Dollar</option>
                <option value="EUR">EUR (€) — Euro</option>
                <option value="GBP">GBP (£) — British Pound</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Monthly Income Target</label>
              <input
                type="number"
                min="0"
                value={incomeTarget}
                onChange={(e) => setIncomeTarget(e.target.value)}
                placeholder="125000"
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Theme Mode</label>
              <select
                value={theme}
                onChange={(e) => setTheme(e.target.value as "light" | "dark")}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
              >
                <option value="dark">Dark Mode</option>
                <option value="light">Light Mode</option>
              </select>
            </div>
          </div>

          <div className="space-y-2 pt-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Budget Utilization Alerts</p>
            <div className="flex flex-wrap gap-4 text-sm">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={alert70} onChange={(e) => setAlert70(e.target.checked)} />
                <span>Notify at 70%</span>
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={alert90} onChange={(e) => setAlert90(e.target.checked)} />
                <span>Notify at 90%</span>
              </label>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={alert100} onChange={(e) => setAlert100(e.target.checked)} />
                <span>Notify at 100%</span>
              </label>
            </div>
          </div>

          <button
            type="submit"
            className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold transition"
          >
            Save Preferences
          </button>
        </form>
      </Card>

      <Card className="p-6">
        <div className="flex items-center gap-2 font-bold text-base mb-4">
          <KeyRound className="h-4 w-4 text-amber-500" />
          <h2>Security & Password</h2>
        </div>
        <form onSubmit={handlePasswordChange} className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">New Password (min 8 chars)</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <button
              type="submit"
              className="px-5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm font-semibold transition"
            >
              Update Password
            </button>
          </div>
        </form>
      </Card>
    </div>
  );
};
