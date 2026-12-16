import React from "react";
import { AlertTriangle, Loader2 } from "lucide-react";

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = "" }) => (
  <div
    className={`rounded-2xl border border-slate-200/80 dark:border-slate-800/90 bg-white dark:bg-slate-900/75 backdrop-blur-sm shadow-sm ${className}`}
  >
    {children}
  </div>
);

export const LoadingState: React.FC<{ label?: string }> = ({ label = "Loading financial intelligence..." }) => (
  <div className="flex flex-col items-center justify-center py-20 text-slate-500 dark:text-slate-400">
    <Loader2 className="h-8 w-8 animate-spin text-brand-500 mb-3" />
    <p className="text-sm font-medium">{label}</p>
  </div>
);

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="flex flex-col items-center justify-center text-center py-14 px-6 rounded-2xl border border-dashed border-slate-300 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/30">
    <div className="h-12 w-12 rounded-xl bg-brand-500/10 text-brand-500 flex items-center justify-center mb-4">
      {icon}
    </div>
    <h3 className="text-base font-semibold text-slate-900 dark:text-white mb-1">{title}</h3>
    <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mb-5">{description}</p>
    {action}
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-600 dark:text-rose-300">
    <div className="flex items-center gap-2.5">
      <AlertTriangle className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="px-3 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 font-medium text-xs transition"
      >
        Retry
      </button>
    )}
  </div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  variant?: "neutral" | "success" | "warning" | "danger" | "info";
}> = ({ children, variant = "neutral" }) => {
  const styles = {
    neutral: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
    success: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20",
    warning: "bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/20",
    danger: "bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/20",
    info: "bg-brand-500/15 text-brand-700 dark:text-brand-300 border border-brand-500/20",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium ${styles[variant]}`}>
      {children}
    </span>
  );
};
