export interface User {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface UserPreferences {
  id: number;
  user_id: number;
  currency: "INR" | "USD" | "EUR" | "GBP";
  currency_symbol: string;
  locale: string;
  monthly_income_target: number | null;
  theme: "light" | "dark";
  alert_threshold_70: boolean;
  alert_threshold_90: boolean;
  alert_threshold_100: boolean;
  updated_at: string;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  type: "income" | "expense";
  icon: string;
  color: string;
  is_default: boolean;
  user_id: number | null;
}

export interface TransactionSplit {
  id: number;
  category_id: number;
  category_name: string | null;
  category_color: string | null;
  amount: number;
  notes: string | null;
}

export interface Transaction {
  id: number;
  user_id: number;
  category_id: number;
  category_name: string | null;
  category_color: string | null;
  amount: number;
  type: "income" | "expense";
  merchant: string;
  description: string | null;
  transaction_at: string;
  payment_method: string;
  notes: string | null;
  is_recurring: boolean;
  subscription_id: number | null;
  receipt_id: number | null;
  source: string;
  is_split?: boolean;
  splits?: TransactionSplit[];
  created_at: string;
  updated_at: string;
}

export interface CategorySuggestResponse {
  category_id: number | null;
  category_name: string | null;
  confidence: number;
  source: string;
  matched_pattern: string | null;
}

export interface TransactionListResponse {
  items: Transaction[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  summary: {
    total_income: number;
    total_expenses: number;
    net_savings: number;
    savings_rate: number;
    transaction_count: number;
  };
}

export interface DashboardResponse {
  period_label: string;
  kpis: {
    total_balance: number;
    monthly_income: number;
    monthly_expenses: number;
    monthly_savings: number;
    savings_rate: number;
    mom_expense_change_pct: number | null;
    mom_income_change_pct: number | null;
    biggest_category: string | null;
    biggest_category_amount: number;
    biggest_category_pct: number;
  };
  monthly_series: Array<{
    month: string;
    income: number;
    expenses: number;
    savings: number;
    savings_rate: number;
  }>;
  category_breakdown: Array<{
    category_id: number;
    category_name: string;
    category_color: string;
    amount: number;
    percentage: number;
    transaction_count: number;
  }>;
  payment_methods: Array<{
    payment_method: string;
    amount: number;
    percentage: number;
    count: number;
  }>;
  insights: Array<{
    type: string;
    severity: string;
    title: string;
    description: string;
  }>;
  upcoming_subscriptions: Array<{
    id: number;
    merchant: string;
    amount: number;
    billing_cycle: string;
    next_billing_date: string | null;
    status: string;
  }>;
  budget_utilization: Array<{
    category_id: number;
    category_name: string;
    category_color: string;
    limit_amount: number;
    spent_amount: number;
    utilization_pct: number;
  }>;
  savings_opportunities: Array<{
    category: string;
    current_spend: number;
    suggested_reduction_pct: number;
    monthly_savings: number;
    annual_savings: number;
  }>;
}

export interface BudgetStatusItem {
  id: number;
  category_id: number;
  category_name: string;
  category_color: string;
  month: string;
  limit_amount: number;
  spent_amount: number;
  remaining_amount: number;
  utilization_pct: number;
  alert_level: "normal" | "warning_70" | "high_90" | "exceeded_100";
  is_recommended: boolean;
  updated_at: string;
}

export interface BudgetRecommendation {
  category_id: number;
  category_name: string;
  avg_monthly_spend: number;
  recommended_limit: number;
  rationale: string;
}

export interface WhatIfResponse {
  category_name: string;
  current_monthly_spending: number;
  reduction_percent: number;
  revised_monthly_spending: number;
  expected_monthly_savings: number;
  estimated_annual_savings: number;
  projected_savings_rate_delta: number | null;
  explanation: string;
}

export interface SavingsGoal {
  id: number;
  name: string;
  target_amount: number;
  current_amount: number;
  remaining_amount: number;
  progress_pct: number;
  target_date: string;
  priority: "low" | "medium" | "high";
  status: "active" | "completed" | "paused";
  notes: string | null;
  months_remaining: number;
  recommended_monthly_contribution: number;
  avg_monthly_surplus: number;
  estimated_completion_date: string | null;
  feasibility_status: "on_track" | "tight" | "at_risk" | "completed";
  warning_message: string | null;
}

export interface SubscriptionItem {
  id: number;
  merchant: string;
  normalized_merchant: string;
  category_id: number | null;
  category_name: string | null;
  amount: number;
  monthly_equivalent: number;
  annual_equivalent: number;
  billing_cycle: "weekly" | "monthly" | "quarterly" | "yearly";
  next_billing_date: string | null;
  last_charged_date: string | null;
  confidence_score: number;
  status: "detected" | "active" | "paused" | "cancelled" | "dismissed";
  is_potentially_forgotten: boolean;
  detected_automatically: boolean;
}

export interface SubscriptionSummary {
  subscriptions: SubscriptionItem[];
  total_monthly_cost: number;
  total_annual_cost: number;
  active_count: number;
  detected_count: number;
  forgotten_count: number;
  upcoming_30d: Array<{
    subscription_id: number;
    merchant: string;
    amount: number;
    due_date: string;
    billing_cycle: string;
    status: string;
  }>;
  monthly_trend: Array<{ month: string; amount: number }>;
}

export interface AnomalyItem {
  insight_id: number;
  transaction_id: number;
  merchant: string;
  category_name: string;
  amount: number;
  transaction_at: string;
  payment_method: string;
  anomaly_score: number;
  severity: string;
  reason: string;
  historical_baseline: number | null;
  multiplier: number | null;
  anomaly_kind: string;
  status: "active" | "confirmed" | "dismissed";
}

export interface AnomalyScanResponse {
  scanned_transactions: number;
  anomalies_detected: number;
  anomalies: AnomalyItem[];
  note: string;
}

export interface ForecastResponse {
  sufficient_data: boolean;
  months_available: number;
  message: string;
  selected_model: string | null;
  model_metrics: Array<{
    model_name: string;
    mae: number;
    rmse: number;
    selected: boolean;
  }>;
  next_month: string | null;
  predicted_next_month_expense: number | null;
  confidence_interval_95: [number, number] | null;
  expected_monthly_income: number | null;
  expected_monthly_savings: number | null;
  predicted_cashflow_3m: Array<{
    month: string;
    predicted_income: number;
    predicted_expense: number;
    predicted_savings: number;
    lower_bound: number;
    upper_bound: number;
  }>;
  historical_vs_predicted: Array<{
    month: string;
    predicted_expense: number;
    lower_bound: number;
    upper_bound: number;
    actual_expense: number | null;
  }>;
  category_forecasts: Array<{
    category_id: number;
    category_name: string;
    category_color: string;
    historical_avg: number;
    predicted_next_month: number;
    lower_bound: number;
    upper_bound: number;
    trend_direction: string;
  }>;
  accuracy_tracker?: {
    sufficient_data: boolean;
    selected_model: string | null;
    evaluated_months_count: number;
    overall_mae: number;
    overall_rmse: number;
    overall_mape_pct: number;
    ci_hit_rate_pct: number;
    records: Array<{
      month: string;
      predicted_expense: number;
      actual_expense: number;
      error: number;
      abs_error: number;
      ape_pct: number;
      within_ci: boolean;
    }>;
  } | null;
}

export interface FinancialHealthScoreResponse {
  total_score: number;
  max_score: number;
  grade: string;
  period_label: string;
  has_data: boolean;
  components: Array<{
    key: string;
    name: string;
    score: number;
    max_score: number;
    status: "strong" | "moderate" | "needs_attention";
    metric_label: string;
    explanation: string;
  }>;
  recommendations: string[];
}

export interface NotificationItem {
  id: number;
  notification_type: "budget_alert" | "upcoming_recurring" | "anomaly" | "goal_reminder";
  severity: "info" | "warning" | "critical";
  title: string;
  message: string;
  action_url: string | null;
  is_read: boolean;
  is_dismissed: boolean;
  created_at: string;
}

export interface NotificationCenterResponse {
  unread_count: number;
  total_count: number;
  notifications: NotificationItem[];
}

export interface CalendarEvent {
  id: string;
  event_date: string;
  event_type: "recurring_payment" | "salary" | "subscription_renewal" | "goal_deadline" | "transaction";
  title: string;
  amount: number | null;
  direction: "income" | "expense" | "neutral" | null;
  category: string | null;
  status: string;
}

export interface FinancialCalendarResponse {
  month: string;
  events: CalendarEvent[];
  summary: {
    month: string;
    total_recurring_outflow: number;
    total_salary_inflow: number;
    upcoming_renewals_count: number;
    goal_deadlines_count: number;
  };
}

export interface CopilotResponse {
  answer: string;
  mode: string;
  tools_used: Array<{
    tool_name: string;
    arguments: Record<string, unknown>;
    result_summary: Record<string, unknown>;
  }>;
  factual_basis: string[];
  hypothetical_or_forecast_notes: string[];
  suggested_followups: string[];
}

export interface ReceiptScanResponse {
  id: number;
  filename: string;
  ocr_engine: string;
  raw_text: string | null;
  extracted_merchant: string | null;
  extracted_date: string | null;
  extracted_total: number | null;
  extracted_items: Array<{ name: string; quantity?: number; price?: number | null }>;
  suggested_category_id: number | null;
  suggested_category: string | null;
  confidence: number;
  status: string;
  created_at: string;
}
