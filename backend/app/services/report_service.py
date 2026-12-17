import io
from datetime import datetime, timezone
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User, UserPreference
from app.services.analytics_service import compute_dashboard
from app.services.anomaly_service import scan_anomalies
from app.services.budget_service import list_budgets_with_status
from app.services.forecast_service import generate_expense_forecast
from app.services.health_score_service import compute_financial_health_score


def _fmt_pdf_money(amount: float | None, currency: str = "INR") -> str:
    val = float(amount or 0.0)
    prefix = "Rs." if currency == "INR" else currency
    return f"{prefix} {val:,.2f}"


def _build_ai_summary_text(
    month_label: str,
    currency: str,
    income: float,
    expenses: float,
    savings: float,
    savings_rate: float,
    health_score: float,
    health_grade: str,
    biggest_cat: Optional[str],
    biggest_pct: float,
    active_anomalies: int,
    predicted_next: Optional[float],
    next_month: Optional[str],
) -> str:
    parts = [
        f"For {month_label}, total recorded income was {_fmt_pdf_money(income, currency)} against "
        f"expenses of {_fmt_pdf_money(expenses, currency)}, resulting in net savings of "
        f"{_fmt_pdf_money(savings, currency)} ({savings_rate:.1f}% savings rate).",
        f"Your overall Financial Health Score stands at {health_score:.1f}/100 ({health_grade}).",
    ]
    if biggest_cat:
        parts.append(
            f"The largest expense category was {biggest_cat}, representing {biggest_pct:.1f}% of monthly spending."
        )
    if active_anomalies > 0:
        parts.append(
            f"ML anomaly detection flagged {active_anomalies} active unusual transaction(s) requiring review."
        )
    if predicted_next is not None and next_month:
        parts.append(
            f"Based on historical trends, projected expenses for {next_month} are "
            f"{_fmt_pdf_money(predicted_next, currency)}."
        )
    return " ".join(parts)


async def _maybe_enhance_summary_with_llm(grounded_summary: str) -> str:
    settings = get_settings()
    if settings.OPENAI_API_KEY:
        try:
            import httpx

            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "temperature": 0.2,
                        "messages": [
                            {
                                "role": "system",
                                "content": "Rewrite this personal finance monthly report summary concisely in 3 sentences without changing or adding any numbers.",
                            },
                            {"role": "user", "content": grounded_summary},
                        ],
                    },
                )
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"].strip()
                    if text:
                        return text
        except Exception:
            pass
    return grounded_summary


async def generate_monthly_pdf_report(
    db: Session,
    user: User,
    month: Optional[str] = None,
) -> tuple[bytes, str]:
    """Generate a downloadable monthly financial PDF report for the authenticated user."""
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    currency = prefs.currency if prefs else "INR"

    dash = compute_dashboard(db, user.id, month=month, months_range=6)
    target_month = dash.period_label if len(dash.period_label) == 7 else datetime.now(timezone.utc).strftime("%Y-%m")
    health = compute_financial_health_score(db, user.id, month=target_month)
    budgets = list_budgets_with_status(db, user.id, month=target_month)
    anomalies = scan_anomalies(db, user.id)
    forecast = generate_expense_forecast(db, user.id)

    active_anoms = [a for a in anomalies.anomalies if a.status != "dismissed"]
    grounded_summary = _build_ai_summary_text(
        month_label=target_month,
        currency=currency,
        income=dash.kpis.monthly_income,
        expenses=dash.kpis.monthly_expenses,
        savings=dash.kpis.monthly_savings,
        savings_rate=dash.kpis.savings_rate,
        health_score=health.total_score,
        health_grade=health.grade,
        biggest_cat=dash.kpis.biggest_category,
        biggest_pct=dash.kpis.biggest_category_pct,
        active_anomalies=anomalies.anomalies_detected,
        predicted_next=forecast.predicted_next_month_expense,
        next_month=forecast.next_month,
    )
    ai_summary = await _maybe_enhance_summary_with_llm(grounded_summary)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"FinSight Monthly Report - {target_month}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "FinTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1e293b"), spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "FinSub", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#64748b"), spaceAfter=12
    )
    section_style = ParagraphStyle(
        "FinSec", parent=styles["Heading2"], fontSize=12.5, textColor=colors.HexColor("#4f46e5"), spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle("FinBody", parent=styles["Normal"], fontSize=9.5, leading=13.5)

    story = []
    story.append(Paragraph(f"FinSight Monthly Financial Report — {target_month}", title_style))
    story.append(
        Paragraph(
            f"Prepared for {user.full_name} ({user.email}) · Currency: {currency} · Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            subtitle_style,
        )
    )

    # AI Executive Summary
    story.append(Paragraph("Executive AI Summary", section_style))
    story.append(Paragraph(ai_summary, body_style))
    story.append(Spacer(1, 8))

    # Financial Summary Table
    story.append(Paragraph("Monthly Financial Summary & Health Score", section_style))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "Monthly Income",
            _fmt_pdf_money(dash.kpis.monthly_income, currency),
            "Monthly Expenses",
            _fmt_pdf_money(dash.kpis.monthly_expenses, currency),
        ],
        [
            "Monthly Savings",
            _fmt_pdf_money(dash.kpis.monthly_savings, currency),
            "Savings Rate",
            f"{dash.kpis.savings_rate:.1f}%",
        ],
        [
            "Cumulative Balance",
            _fmt_pdf_money(dash.kpis.total_balance, currency),
            "Health Score",
            f"{health.total_score:.1f}/100 ({health.grade})",
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[42 * mm, 46 * mm, 42 * mm, 46 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#312e81")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # Category Breakdown
    story.append(Paragraph("Category Breakdown", section_style))
    if dash.category_breakdown:
        cat_rows = [["Category", "Transactions", "Amount", "Share"]]
        for c in dash.category_breakdown:
            cat_rows.append(
                [c.category_name, str(c.transaction_count), _fmt_pdf_money(c.amount, currency), f"{c.percentage:.1f}%"]
            )
        cat_table = Table(cat_rows, colWidths=[68 * mm, 32 * mm, 46 * mm, 30 * mm])
        cat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(cat_table)
    else:
        story.append(Paragraph("No expense transactions recorded for this period.", body_style))
    story.append(Spacer(1, 8))

    # Budget Performance
    story.append(Paragraph("Budget Performance", section_style))
    if budgets:
        b_rows = [["Category", "Limit", "Spent", "Utilization", "Status"]]
        for b in budgets:
            b_rows.append(
                [
                    b.category_name,
                    _fmt_pdf_money(b.limit_amount, currency),
                    _fmt_pdf_money(b.spent_amount, currency),
                    f"{b.utilization_pct:.1f}%",
                    b.alert_level.replace("_", " ").title(),
                ]
            )
        b_table = Table(b_rows, colWidths=[48 * mm, 35 * mm, 35 * mm, 26 * mm, 32 * mm])
        b_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(b_table)
    else:
        story.append(Paragraph("No monthly budgets configured for this period.", body_style))
    story.append(Spacer(1, 8))

    # Anomalies & ML Forecasting
    story.append(Paragraph("Detected Anomalies & ML Forecasting", section_style))
    if active_anoms:
        for a in active_anoms[:5]:
            story.append(
                Paragraph(
                    f"• <b>{a.merchant}</b> ({_fmt_pdf_money(a.amount, currency)}, {a.category_name}): {a.reason}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("No active spending anomalies flagged.", body_style))

    story.append(Spacer(1, 5))
    if forecast.sufficient_data and forecast.predicted_next_month_expense is not None:
        ci = forecast.confidence_interval_95 or (0.0, 0.0)
        acc = forecast.accuracy_tracker
        acc_str = (
            f" | Backtest MAE: {_fmt_pdf_money(acc.overall_mae, currency)}, RMSE: {_fmt_pdf_money(acc.overall_rmse, currency)}"
            if acc and acc.sufficient_data
            else ""
        )
        story.append(
            Paragraph(
                f"<b>Forecast ({forecast.next_month})</b> via {forecast.selected_model}: "
                f"Expected Expense {_fmt_pdf_money(forecast.predicted_next_month_expense, currency)} "
                f"(95% CI: {_fmt_pdf_money(ci[0], currency)} – {_fmt_pdf_money(ci[1], currency)}), "
                f"Expected Savings {_fmt_pdf_money(forecast.expected_monthly_savings, currency)}{acc_str}.",
                body_style,
            )
        )
    else:
        story.append(Paragraph(forecast.message, body_style))

    doc.build(story)
    pdf_bytes = buf.getvalue()
    buf.close()
    filename = f"finsight_report_{target_month}.pdf"
    return pdf_bytes, filename
