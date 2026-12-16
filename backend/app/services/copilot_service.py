import json
import re
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.copilot import CopilotQueryRequest, CopilotQueryResponse, ToolExecutionRecord
from app.services.copilot_tools import TOOL_DECLARATIONS, execute_tool

SYSTEM_PROMPT = """You are FinSight AI Financial Copilot, an analytical personal finance assistant for Indian users (INR / ₹).
STRICT RULES:
1. NEVER invent, estimate, or hallucinate any transaction, merchant, balance, or financial number.
2. You MUST call the provided backend financial tools to retrieve real user data and perform all calculations.
3. Explicitly separate **Historical Facts** (observed transactions/budgets) from **Predictions / Hypothetical Scenarios** (forecasts, what-if simulations, affordability advice).
4. Explain your reasoning clearly and concisely with ₹ formatting."""

CATEGORY_KEYWORDS = {
    "food": "Food",
    "dining": "Food",
    "restaurant": "Food",
    "swiggy": "Food",
    "zomato": "Food",
    "grocer": "Groceries",
    "shopping": "Shopping",
    "amazon": "Shopping",
    "flipkart": "Shopping",
    "transport": "Transportation",
    "uber": "Transportation",
    "ola": "Transportation",
    "rent": "Rent",
    "housing": "Rent",
    "health": "Healthcare",
    "medical": "Healthcare",
    "entertain": "Entertainment",
    "movie": "Entertainment",
    "utilit": "Utilities",
    "bill": "Utilities",
    "educat": "Education",
    "subscri": "Subscriptions",
}


def _extract_category_from_question(q_low: str) -> str | None:
    for kw, cat_name in CATEGORY_KEYWORDS.items():
        if kw in q_low:
            return cat_name
    return None


def _extract_amount_from_question(q: str) -> float | None:
    m = re.search(r"(?:₹|rs\.?|inr)?\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k|lakh|lac)?", q, re.I)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    if unit == "k":
        val *= 1000.0
    elif unit in ("lakh", "lac"):
        val *= 100000.0
    return val


def _run_local_tool_engine(db: Session, user_id: int, question: str) -> CopilotQueryResponse:
    q = question.strip()
    q_low = q.lower()
    tools_used: list[ToolExecutionRecord] = []
    factual_basis: list[str] = []
    hypothetical_notes: list[str] = []
    answer_parts: list[str] = []

    def call_and_record(name: str, args: dict[str, Any]) -> dict[str, Any]:
        res = execute_tool(db, user_id, name, args)
        tools_used.append(ToolExecutionRecord(tool_name=name, arguments=args, result_summary=res))
        return res

    matched_intent = False

    # 1. What-If reduction simulation
    if any(w in q_low for w in ("what if", "reduce", "cut ", "save if", "trim")):
        pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", q_low)
        pct = float(pct_match.group(1)) if pct_match else 15.0
        cat = _extract_category_from_question(q_low)
        res = call_and_record("simulate_what_if_savings", {"category_name": cat, "reduction_percent": pct})
        matched_intent = True
        factual_basis.append(
            f"Historical baseline ({res['category_name']}): average ₹{res['current_monthly_spending']:,.2f}/month."
        )
        hypothetical_notes.append(
            f"Hypothetical {res['reduction_percent']:.0f}% reduction yields ₹{res['expected_monthly_savings']:,.2f}/month "
            f"(₹{res['estimated_annual_savings']:,.2f}/year)."
        )
        answer_parts.append(
            f"**Historical Baseline:** Your recent average spending on **{res['category_name']}** is "
            f"**₹{res['current_monthly_spending']:,.2f}/month**.\n\n"
            f"**Hypothetical Simulation ({res['reduction_percent']:.0f}% reduction):**\n"
            f"- Revised monthly spend: **₹{res['revised_monthly_spending']:,.2f}**\n"
            f"- Expected monthly savings: **₹{res['expected_monthly_savings']:,.2f}**\n"
            f"- Estimated annual savings: **₹{res['estimated_annual_savings']:,.2f}**"
        )

    # 2. Affordability check
    elif any(w in q_low for w in ("afford", "buy ", "purchase")):
        amt = _extract_amount_from_question(q) or 10000.0
        res = call_and_record("check_affordability", {"purchase_amount": amt, "item_description": "Planned Purchase"})
        matched_intent = True
        factual_basis.append(
            f"Current balance ₹{res['total_balance']:,.2f}; {res['month']} surplus ₹{res['monthly_savings_surplus']:,.2f}."
        )
        hypothetical_notes.append(
            f"Affordability assessment ({res['verdict']}) factors in ₹{res['active_goal_monthly_need']:,.2f}/mo goal commitments."
        )
        verdict_label = res["verdict"].replace("_", " ").title()
        answer_parts.append(
            f"**Affordability Verdict for ₹{res['purchase_amount']:,.2f}: {verdict_label}**\n\n"
            f"**Historical Facts ({res['month']}):**\n"
            f"- Income: ₹{res['monthly_income']:,.2f} | Expenses: ₹{res['monthly_expenses']:,.2f}\n"
            f"- Monthly Savings Surplus: ₹{res['monthly_savings_surplus']:,.2f} | Cumulative Balance: ₹{res['total_balance']:,.2f}\n\n"
            f"**Recommendation & Impact:** {res['explanation']}"
        )

    # 3. Three biggest spending problems
    elif any(w in q_low for w in ("problem", "issue", "leak", "overspend", "biggest spending", "improve")):
        res = call_and_record("top_spending_problems", {})
        matched_intent = True
        problems = res.get("problems", [])
        if not problems:
            answer_parts.append("No major spending problems detected in your recorded history yet.")
        else:
            lines = [f"**Top Spending Problems Detected ({res['month']}):**"]
            for i, p in enumerate(problems, 1):
                lines.append(f"{i}. **{p['title']}** — {p['detail']}\n   *Recommendation:* {p['recommendation']}")
                factual_basis.append(p["title"])
            answer_parts.append("\n".join(lines))

    # 4. Month-over-Month comparison
    elif any(w in q_low for w in ("compare", "last month", "previous month", "mom", "month over month")):
        res = call_and_record("compare_periods", {})
        matched_intent = True
        if not res.get("has_data"):
            answer_parts.append("You don't have any recorded transactions yet to compare months.")
        elif not res.get("has_previous_month"):
            answer_parts.append(
                f"Only one month ({res['current_month']}) of data is available so far: "
                f"₹{res['current_expenses']:,.2f} spent vs ₹{res['current_income']:,.2f} earned."
            )
        else:
            direction = "higher" if res["expense_difference"] > 0 else "lower"
            pct_str = f" ({abs(res['expense_change_pct']):.1f}%)" if res["expense_change_pct"] is not None else ""
            shifts = "\n".join(
                f"- {s['category']}: ₹{s['current']:,.2f} vs ₹{s['previous']:,.2f} ({s['change']:+,.2f})"
                for s in res["biggest_category_shifts"][:4]
            )
            factual_basis.append(
                f"{res['current_month']} expenses ₹{res['current_expenses']:,.2f} vs {res['previous_month']} ₹{res['previous_expenses']:,.2f}."
            )
            answer_parts.append(
                f"**Historical Month-over-Month Comparison ({res['current_month']} vs {res['previous_month']}):**\n"
                f"- **{res['current_month']} Expenses:** ₹{res['current_expenses']:,.2f}\n"
                f"- **{res['previous_month']} Expenses:** ₹{res['previous_expenses']:,.2f}\n"
                f"- **Net Change:** ₹{abs(res['expense_difference']):,.2f} {direction}{pct_str}\n\n"
                f"**Largest Category Shifts:**\n{shifts}"
            )

    # 5. Which category consumes most of my income
    elif any(w in q_low for w in ("most of my income", "consumes", "highest category", "top category", "most on")):
        res = call_and_record("top_income_consuming_categories", {})
        matched_intent = True
        cats = res.get("top_categories", [])
        if not cats:
            answer_parts.append("No expense transactions found for the current period.")
        else:
            top = cats[0]
            inc_str = f" (**{top['pct_of_income']:.1f}%** of your ₹{res['monthly_income']:,.2f} income)" if top["pct_of_income"] is not None else ""
            breakdown = "\n".join(
                f"- {c['category']}: ₹{c['amount']:,.2f} ({c['pct_of_expenses']:.1f}% of expenses"
                + (f", {c['pct_of_income']:.1f}% of income)" if c["pct_of_income"] is not None else ")")
                for c in cats[:4]
            )
            factual_basis.append(f"Top category in {res['month']}: {top['category']} at ₹{top['amount']:,.2f}.")
            answer_parts.append(
                f"**Historical Facts ({res['month']}):**\n"
                f"**{top['category']}** consumes the largest share at **₹{top['amount']:,.2f}**{inc_str}.\n\n"
                f"**Top Categories Breakdown:**\n{breakdown}"
            )

    # 6. Forecast / Next month prediction
    elif any(w in q_low for w in ("forecast", "predict", "next month", "future", "expect")):
        res = call_and_record("get_forecast_summary", {})
        matched_intent = True
        if not res["sufficient_data"]:
            answer_parts.append(f"**Forecast Notice:** {res['message']}")
        else:
            ci = res["confidence_interval_95"]
            hypothetical_notes.append(
                f"Statistical forecast via {res['selected_model']} ({res['months_available']} months history)."
            )
            answer_parts.append(
                f"**Predictive Forecast for {res['next_month']}** *(Model: {res['selected_model']})*:\n"
                f"- Predicted Expenses: **₹{res['predicted_next_month_expense']:,.2f}** "
                f"(95% CI: ₹{ci[0]:,.2f} – ₹{ci[1]:,.2f})\n"
                f"- Expected Income: ₹{res['expected_monthly_income']:,.2f}\n"
                f"- Projected Monthly Savings: **₹{res['expected_monthly_savings']:,.2f}**"
            )

    # 7. Category spending query ("How much did I spend on food this month?")
    if not matched_intent:
        cat = _extract_category_from_question(q_low)
        res = call_and_record("get_category_spend", {"category_query": cat})
        factual_basis.append(
            f"{res['month']} {res['category']} spend: ₹{res['total_spent']:,.2f} across {res['transaction_count']} transactions."
        )
        if res["transaction_count"] == 0:
            answer_parts.append(
                f"**Historical Facts ({res['month']}):** No expenses recorded for **{res['category']}**."
            )
        else:
            merch_lines = "\n".join(
                f"- {m['merchant']}: ₹{m['amount']:,.2f}" for m in res["top_merchants"]
            )
            answer_parts.append(
                f"**Historical Facts ({res['month']}):**\n"
                f"You spent **₹{res['total_spent']:,.2f}** on **{res['category']}** across "
                f"**{res['transaction_count']}** transaction(s).\n\n"
                f"**Top Merchants:**\n{merch_lines}"
            )

    followups = [
        "Compare my expenses with last month",
        "What are my three biggest spending problems?",
        "How much can I save if I reduce shopping expenses by 15%?",
    ]
    return CopilotQueryResponse(
        answer="\n\n".join(answer_parts),
        mode="local_tool_engine",
        tools_used=tools_used,
        factual_basis=factual_basis,
        hypothetical_or_forecast_notes=hypothetical_notes,
        suggested_followups=followups,
    )


async def _run_openai_copilot(db: Session, user_id: int, req: CopilotQueryRequest, api_key: str, model: str) -> CopilotQueryResponse:
    openai_tools = [{"type": "function", "function": decl} for decl in TOOL_DECLARATIONS]
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in req.history[-6:]:
        messages.append({"role": h.role, "content": h.content})
    messages.append({"role": "user", "content": req.question})

    tools_used: list[ToolExecutionRecord] = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for _ in range(3):
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "messages": messages, "tools": openai_tools, "temperature": 0.2},
            )
            resp.raise_for_status()
            data = resp.json()
            msg = data["choices"][0]["message"]
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                return CopilotQueryResponse(
                    answer=msg.get("content", ""),
                    mode="openai",
                    tools_used=tools_used,
                    factual_basis=[f"Executed {t.tool_name}" for t in tools_used],
                    hypothetical_or_forecast_notes=[],
                    suggested_followups=[
                        "Can I afford a ₹10,000 purchase based on my current budget?",
                        "What are my three biggest spending problems?",
                    ],
                )
            messages.append(msg)
            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
                result = execute_tool(db, user_id, fn_name, fn_args)
                tools_used.append(ToolExecutionRecord(tool_name=fn_name, arguments=fn_args, result_summary=result))
                messages.append(
                    {"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(result)}
                )

    return _run_local_tool_engine(db, user_id, req.question)


async def _run_gemini_copilot(db: Session, user_id: int, req: CopilotQueryRequest, api_key: str, model: str) -> CopilotQueryResponse:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    contents: list[dict[str, Any]] = [
        {"role": "user", "parts": [{"text": f"{SYSTEM_PROMPT}\n\nUser Question: {req.question}"}]}
    ]
    tools_payload = [{"functionDeclarations": TOOL_DECLARATIONS}]
    tools_used: list[ToolExecutionRecord] = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for _ in range(3):
            resp = await client.post(url, json={"contents": contents, "tools": tools_payload})
            resp.raise_for_status()
            data = resp.json()
            cand = data["candidates"][0]["content"]
            parts = cand.get("parts", [])
            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not fn_calls:
                text = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                return CopilotQueryResponse(
                    answer=text,
                    mode="gemini",
                    tools_used=tools_used,
                    factual_basis=[f"Executed {t.tool_name}" for t in tools_used],
                    hypothetical_or_forecast_notes=[],
                    suggested_followups=[
                        "Compare my expenses with last month",
                        "How much can I save if I reduce shopping expenses by 15%?",
                    ],
                )
            contents.append(cand)
            fn_responses = []
            for fc in fn_calls:
                fn_name = fc["name"]
                fn_args = fc.get("args") or {}
                result = execute_tool(db, user_id, fn_name, fn_args)
                tools_used.append(ToolExecutionRecord(tool_name=fn_name, arguments=fn_args, result_summary=result))
                fn_responses.append(
                    {"functionResponse": {"name": fn_name, "response": {"result": result}}}
                )
            contents.append({"role": "user", "parts": fn_responses})

    return _run_local_tool_engine(db, user_id, req.question)


async def ask_financial_copilot(db: Session, user_id: int, req: CopilotQueryRequest) -> CopilotQueryResponse:
    settings = get_settings()
    provider = settings.LLM_PROVIDER.lower()

    if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            return await _run_openai_copilot(db, user_id, req, settings.OPENAI_API_KEY, settings.OPENAI_MODEL)
        except Exception:
            pass

    if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            return await _run_gemini_copilot(db, user_id, req, settings.GEMINI_API_KEY, settings.GEMINI_MODEL)
        except Exception:
            pass

    return _run_local_tool_engine(db, user_id, req.question)
