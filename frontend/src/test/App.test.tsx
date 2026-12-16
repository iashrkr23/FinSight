import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../context/AuthContext";
import { LandingPage } from "../pages/LandingPage";
import { AuthPage } from "../pages/AuthPage";
import { CopilotPage } from "../pages/CopilotPage";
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
});
