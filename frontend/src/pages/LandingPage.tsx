import React from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bot,
  LineChart,
  Moon,
  ReceiptText,
  Repeat,
  ShieldAlert,
  Sparkles,
  Sun,
  Target,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";

const FEATURES = [
  {
    icon: LineChart,
    title: "Multi-Model Expense Forecasting",
    desc: "Evaluates Moving Average, Holt Exponential Smoothing, and Ridge Regression with 95% confidence intervals.",
  },
  {
    icon: ShieldAlert,
    title: "Isolation Forest Anomaly Detection",
    desc: "Detects category spikes, sudden increases, and near-duplicate charges without falsely accusing normal bills.",
  },
  {
    icon: Bot,
    title: "Tool-Grounded AI Copilot",
    desc: "Answers natural-language questions using verified Python backend calculations — zero invented statistics.",
  },
  {
    icon: Repeat,
    title: "Subscription Intelligence",
    desc: "Automatically discovers recurring payments, calculates annual impact, and flags potentially forgotten plans.",
  },
  {
    icon: ReceiptText,
    title: "Indian Receipt OCR Scanner",
    desc: "Extracts merchant, GST bill date, line items, and totals from receipt images with category auto-suggestion.",
  },
  {
    icon: Target,
    title: "Smart Budgets & Goal Feasibility",
    desc: "70/90/100% budget alerts, interactive What-If savings simulator, and real-surplus goal completion estimates.",
  },
];

export const LandingPage: React.FC = () => {
  const { user, theme, setTheme, demoLogin } = useAuth();
  const navigate = useNavigate();

  const handleDemo = async () => {
    await demoLogin();
    navigate("/dashboard");
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="border-b border-slate-200/80 dark:border-slate-800/80 bg-white/80 dark:bg-slate-950/80 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-brand-500 to-emerald-500 flex items-center justify-center text-white shadow-md">
              <Sparkles className="h-5 w-5" />
            </div>
            <span className="font-bold text-xl tracking-tight">FinSight</span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-900 transition"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            {user ? (
              <Link
                to="/dashboard"
                className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold transition flex items-center gap-2"
              >
                Open Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/auth"
                  className="px-4 py-2 rounded-xl text-sm font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-900 transition"
                >
                  Sign In
                </Link>
                <button
                  onClick={handleDemo}
                  className="px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-500 text-white text-sm font-semibold transition shadow-sm"
                >
                  Try Live Demo
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16 pb-20">
        <div className="grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-500/10 border border-brand-500/20 text-brand-600 dark:text-brand-300 text-xs font-semibold">
              <Sparkles className="h-3.5 w-3.5" />
              AI-Powered Personal Finance Intelligence Platform
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.1]">
              Turn raw transactions into{" "}
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-brand-500 to-emerald-400">
                predictive clarity.
              </span>
            </h1>
            <p className="text-lg text-slate-600 dark:text-slate-400 max-w-2xl leading-relaxed">
              Built for Indian personal finance conventions (INR / ₹, UPI, credit cards, GST receipts). FinSight combines
              machine learning anomaly detection, statistical expense forecasting, OCR receipt scanning, and a
              tool-grounded AI Copilot.
            </p>
            <div className="flex flex-wrap items-center gap-4 pt-2">
              <button
                onClick={handleDemo}
                className="px-6 py-3.5 rounded-xl bg-brand-600 hover:bg-brand-500 text-white font-semibold shadow-lg shadow-brand-600/25 transition flex items-center gap-2"
              >
                Launch Seeded Demo Account <ArrowRight className="h-4 w-4" />
              </button>
              <Link
                to="/auth"
                className="px-6 py-3.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-900 font-semibold transition"
              >
                Create Personal Account
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-6 shadow-2xl space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold">
                    Intelligence Snapshot
                  </p>
                  <p className="text-2xl font-bold tabular-nums mt-0.5">₹4,82,450</p>
                </div>
                <span className="px-3 py-1 rounded-full bg-emerald-500/15 text-emerald-500 text-xs font-semibold">
                  +34.2% Savings Rate
                </span>
              </div>

              <div className="space-y-3 pt-2">
                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/60 dark:border-slate-700/50">
                  <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                    <span>ML Forecast (Next Month)</span>
                    <span className="text-brand-500 font-semibold">95% CI</span>
                  </div>
                  <p className="text-base font-bold tabular-nums mt-1">₹64,200 ± ₹5,400</p>
                </div>

                <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/20">
                  <p className="text-xs font-semibold text-amber-600 dark:text-amber-300">
                    Anomaly Flagged · Isolation Forest
                  </p>
                  <p className="text-sm text-slate-700 dark:text-slate-200 mt-0.5">
                    Croma Electronics (₹38,500) is 4.8x your typical Shopping median.
                  </p>
                </div>

                <div className="p-3.5 rounded-xl bg-brand-500/10 border border-brand-500/20">
                  <p className="text-xs font-semibold text-brand-600 dark:text-brand-300">
                    AI Copilot · Verified Backend Calculation
                  </p>
                  <p className="text-sm text-slate-700 dark:text-slate-200 mt-0.5">
                    Cutting Shopping by 15% frees ₹2,850/month (₹34,200/year) toward your MacBook Pro goal.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-24">
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 p-6 hover:border-brand-500/40 transition"
            >
              <div className="h-11 w-11 rounded-xl bg-brand-500/10 text-brand-500 flex items-center justify-center mb-4">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="font-bold text-lg mb-2">{title}</h3>
              <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
