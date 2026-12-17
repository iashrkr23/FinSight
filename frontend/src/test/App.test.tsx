import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../context/AuthContext";
import { LandingPage } from "../pages/LandingPage";
import { AuthPage } from "../pages/AuthPage";
import { CopilotPage } from "../pages/CopilotPage";
import { DashboardPage } from "../pages/DashboardPage";
import { CalendarPage } from "../pages/CalendarPage";
import { formatCurrency } from "../utils/format";

describe("FinSight Frontend Components & Utilities", () => {
  it("formats Indian Rupee amounts with en-IN numbering", () => {
    expect(formatCurrency(124500, "INR", "en-IN")).toBe("₹1,24,500");
  });

  it("renders LandingPage with key FinSight intelligence callouts", () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <LandingPage />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getAllByText(/FinSight/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Launch Seeded Demo Account/i)).toBeInTheDocument();
    expect(screen.getByText(/Isolation Forest Anomaly Detection/i)).toBeInTheDocument();
  });

  it("renders AuthPage with Sign In, Create Account, and Demo login", () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <AuthPage />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(screen.getByText(/Sign In to FinSight/i)).toBeInTheDocument();
    expect(screen.getByText(/Create Account/i)).toBeInTheDocument();
    expect(screen.getByText(/Sign In with Seeded Demo Data/i)).toBeInTheDocument();
  });

  it("renders CopilotPage with all 6 canonical quick prompt buttons", () => {
    vi.stubGlobal("fetch", vi.fn());
    render(
      <MemoryRouter>
        <CopilotPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/How much did I spend on food this month\?/i)).toBeInTheDocument();
    expect(screen.getByText(/Compare my expenses with last month/i)).toBeInTheDocument();
    expect(screen.getByText(/What are my three biggest spending problems\?/i)).toBeInTheDocument();
  });

  it("renders DashboardPage with Financial Health Score and Monthly PDF Report action", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/analytics/dashboard")) {
        return new Response(
          JSON.stringify({
            period_label: "2026-12",
            kpis: {
              total_balance: 300000,
              monthly_income: 115000,
              monthly_expenses: 55000,
              monthly_savings: 60000,
              savings_rate: 52.2,
              mom_expense_change_pct: -4.0,
              mom_income_change_pct: 0,
              biggest_category: "Rent & Housing",
              biggest_category_amount: 26500,
              biggest_category_pct: 48.2,
            },
            monthly_series: [{ month: "2026-12", income: 115000, expenses: 55000, savings: 60000, savings_rate: 52.2 }],
            category_breakdown: [],
            payment_methods: [],
            insights: [],
            upcoming_subscriptions: [],
            budget_utilization: [],
            savings_opportunities: [],
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      if (url.includes("/ml/forecast")) {
        return new Response(
          JSON.stringify({
            sufficient_data: false,
            months_available: 1,
            message: "Need 3 months",
            model_metrics: [],
            predicted_cashflow_3m: [],
            historical_vs_predicted: [],
            category_forecasts: [],
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      if (url.includes("/analytics/health-score")) {
        return new Response(
          JSON.stringify({
            total_score: 86,
            max_score: 100,
            grade: "Excellent",
            period_label: "2026-12",
            has_data: true,
            components: [
              {
                key: "savings_rate",
                name: "Savings Rate",
                score: 25,
                max_score: 25,
                status: "strong",
                metric_label: "52.2% savings rate",
                explanation: "Strong savings rate",
              },
            ],
            recommendations: ["Keep saving consistently."],
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      }
      return new Response("{}", { status: 200, headers: { "content-type": "application/json" } });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AuthProvider>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Financial Health Score/i)).toBeInTheDocument();
      expect(screen.getByText(/Excellent/i)).toBeInTheDocument();
      expect(screen.getByText(/Monthly PDF Report/i)).toBeInTheDocument();
    });
  });

  it("renders CalendarPage with scheduled recurring and goal deadline events", async () => {
    const todayYm = new Date().toISOString().slice(0, 7);
    const fetchMock = vi.fn(async () => {
      return new Response(
        JSON.stringify({
          month: todayYm,
          events: [
            {
              id: "sal-1",
              event_date: `${todayYm}-01`,
              event_type: "salary",
              title: "Salary: TechNova",
              amount: 115000,
              direction: "income",
              category: "Salary",
              status: "recorded",
            },
            {
              id: "goal-1",
              event_date: `${todayYm}-20`,
              event_type: "goal_deadline",
              title: "Goal Target: Emergency Fund",
              amount: 25000,
              direction: "neutral",
              category: "Savings Goal",
              status: "deadline",
            },
          ],
          summary: {
            month: todayYm,
            total_recurring_outflow: 27149,
            total_salary_inflow: 115000,
            upcoming_renewals_count: 2,
            goal_deadlines_count: 1,
          },
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AuthProvider>
        <MemoryRouter>
          <CalendarPage />
        </MemoryRouter>
      </AuthProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Financial Calendar/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Salary: TechNova/i).length).toBeGreaterThan(0);
      expect(screen.getAllByText(/Goal Target: Emergency Fund/i).length).toBeGreaterThan(0);
    });
  });
});
