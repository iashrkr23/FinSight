from datetime import datetime, timezone
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sqlalchemy.orm import Session, joinedload

from app.models.transaction import Transaction
from app.schemas.ml import (
    CategoryForecastItem,
    ForecastAccuracyRecord,
    ForecastAccuracySummary,
    ForecastPoint,
    ForecastResponse,
    ModelEvaluationMetric,
)


def _add_months(ym: str, delta: int) -> str:
    y, m = map(int, ym.split("-"))
    m += delta
    while m > 12:
        m -= 12
        y += 1
    while m <= 0:
        m += 12
        y -= 1
    return f"{y:04d}-{m:02d}"


def _moving_average_predict(series: np.ndarray) -> float:
    window = series[-3:] if len(series) >= 3 else series
    weights = np.arange(1, len(window) + 1, dtype=float)
    weights /= weights.sum()
    return float(np.dot(window, weights))


def _holt_smoothing_predict(series: np.ndarray, alpha: float = 0.5, beta: float = 0.25) -> float:
    if len(series) == 1:
        return float(series[0])
    level = float(series[0])
    trend = float(series[1] - series[0])
    for val in series[1:]:
        prev_level = level
        level = alpha * float(val) + (1.0 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * trend
    return max(0.0, float(level + trend))


def _ridge_regression_predict(series: np.ndarray) -> float:
    if len(series) < 2:
        return float(series[-1])
    X = np.arange(len(series), dtype=float).reshape(-1, 1)
    model = Ridge(alpha=1.0)
    model.fit(X, series)
    pred = float(model.predict(np.array([[float(len(series))]]))[0])
    return max(0.0, pred)


def _evaluate_models(series: np.ndarray) -> tuple[str, list[ModelEvaluationMetric], float]:
    candidates: dict[str, Callable[[np.ndarray], float]] = {
        "Weighted Moving Average": _moving_average_predict,
        "Holt Exponential Smoothing": _holt_smoothing_predict,
        "Ridge Time-Series Regression": _ridge_regression_predict,
    }
    min_train = 2
    errors_by_model: dict[str, list[float]] = {name: [] for name in candidates}

    for i in range(min_train, len(series)):
        train = series[:i]
        actual = float(series[i])
        for name, fn in candidates.items():
            pred = fn(train)
            errors_by_model[name].append(actual - pred)

    metrics: list[ModelEvaluationMetric] = []
    best_name = "Weighted Moving Average"
    best_rmse = float("inf")
    best_resid_std = float(np.std(series)) if len(series) > 1 else 0.0

    for name, errs in errors_by_model.items():
        if errs:
            arr = np.array(errs, dtype=float)
            mae = float(np.mean(np.abs(arr)))
            rmse = float(np.sqrt(np.mean(arr**2)))
            resid_std = float(np.std(arr)) if len(arr) > 1 else mae
        else:
            mae = 0.0
            rmse = 0.0
            resid_std = float(np.std(series)) if len(series) > 1 else 0.0

        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_resid_std = max(resid_std, rmse * 0.85)

        metrics.append(
            ModelEvaluationMetric(
                model_name=name,
                mae=round(mae, 2),
                rmse=round(rmse, 2),
                selected=False,
            )
        )

    for m in metrics:
        if m.model_name == best_name:
            m.selected = True

    return best_name, metrics, best_resid_std


def generate_expense_forecast(db: Session, user_id: int) -> ForecastResponse:
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.asc())
        .all()
    )
    if not rows:
        return ForecastResponse(
            sufficient_data=False,
            months_available=0,
            message="No transaction history available. Add at least 3 months of transactions to generate forecasts.",
            model_metrics=[],
            predicted_cashflow_3m=[],
            historical_vs_predicted=[],
            category_forecasts=[],
            accuracy_tracker=ForecastAccuracySummary(sufficient_data=False),
        )

    records = [
        {
            "month": r.transaction_at.strftime("%Y-%m"),
            "type": r.type,
            "amount": float(r.amount),
            "category_id": r.category_id,
            "category_name": r.category.name if r.category else "Other",
            "category_color": r.category.color if r.category else "#6366f1",
        }
        for r in rows
    ]
    df = pd.DataFrame(records)

    monthly_piv = (
        df.groupby(["month", "type"])["amount"]
        .sum()
        .unstack(fill_value=0.0)
        .sort_index()
    )
    if "expense" not in monthly_piv.columns:
        monthly_piv["expense"] = 0.0
    if "income" not in monthly_piv.columns:
        monthly_piv["income"] = 0.0

    # Exclude partial current month from model training if we have enough completed months,
    # while keeping it for actual-vs-predicted comparison!
    all_months = list(monthly_piv.index)
    current_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    completed_months = [m for m in all_months if m != current_ym]
    train_months = completed_months if len(completed_months) >= 3 else all_months

    if len(train_months) < 3:
        return ForecastResponse(
            sufficient_data=False,
            months_available=len(train_months),
            message=(
                f"Insufficient historical data ({len(train_months)} month(s) found). "
                "FinSight avoids unreliable predictions until at least 3 months of expense history are available."
            ),
            model_metrics=[],
            predicted_cashflow_3m=[],
            historical_vs_predicted=[],
            category_forecasts=[],
            accuracy_tracker=ForecastAccuracySummary(sufficient_data=False),
        )

    exp_series = monthly_piv.loc[train_months, "expense"].to_numpy(dtype=float)
    inc_series = monthly_piv.loc[train_months, "income"].to_numpy(dtype=float)

    best_name, model_metrics, resid_std = _evaluate_models(exp_series)
    fn_map = {
        "Weighted Moving Average": _moving_average_predict,
        "Holt Exponential Smoothing": _holt_smoothing_predict,
        "Ridge Time-Series Regression": _ridge_regression_predict,
    }
    chosen_fn = fn_map[best_name]

    # Build historical actual vs one-step-ahead predicted series + Walk-forward Accuracy Tracker
    historical_vs_predicted: list[ForecastPoint] = []
    accuracy_records: list[ForecastAccuracyRecord] = []
    for i, m in enumerate(all_months):
        actual_val = float(monthly_piv.loc[m, "expense"])
        if i < 2:
            pred_val = actual_val
            margin = actual_val * 0.12
        else:
            prior = monthly_piv.loc[all_months[:i], "expense"].to_numpy(dtype=float)
            pred_val = chosen_fn(prior)
            margin = max(1.96 * resid_std, pred_val * 0.08)
            low_b = max(0.0, pred_val - margin)
            high_b = pred_val + margin
            if m in train_months:
                err = actual_val - pred_val
                abs_err = abs(err)
                ape = (abs_err / actual_val * 100.0) if actual_val > 0 else 0.0
                accuracy_records.append(
                    ForecastAccuracyRecord(
                        month=str(m),
                        predicted_expense=round(pred_val, 2),
                        actual_expense=round(actual_val, 2),
                        error=round(err, 2),
                        abs_error=round(abs_err, 2),
                        ape_pct=round(ape, 2),
                        within_ci=(low_b <= actual_val <= high_b),
                    )
                )
        historical_vs_predicted.append(
            ForecastPoint(
                month=str(m),
                predicted_expense=round(pred_val, 2),
                lower_bound=round(max(0.0, pred_val - margin), 2),
                upper_bound=round(pred_val + margin, 2),
                actual_expense=round(actual_val, 2),
            )
        )

    if accuracy_records:
        errs_arr = np.array([r.error for r in accuracy_records], dtype=float)
        overall_mae = round(float(np.mean(np.abs(errs_arr))), 2)
        overall_rmse = round(float(np.sqrt(np.mean(errs_arr**2))), 2)
        overall_mape = round(float(np.mean([r.ape_pct for r in accuracy_records])), 2)
        ci_hits = sum(1 for r in accuracy_records if r.within_ci)
        ci_hit_rate = round((ci_hits / len(accuracy_records)) * 100.0, 1)
    else:
        overall_mae = 0.0
        overall_rmse = 0.0
        overall_mape = 0.0
        ci_hit_rate = 0.0

    accuracy_tracker = ForecastAccuracySummary(
        sufficient_data=True,
        selected_model=best_name,
        evaluated_months_count=len(accuracy_records),
        overall_mae=overall_mae,
        overall_rmse=overall_rmse,
        overall_mape_pct=overall_mape,
        ci_hit_rate_pct=ci_hit_rate,
        records=accuracy_records,
    )

    # Forecast next 3 months iteratively
    last_train_month = train_months[-1]
    next_month = _add_months(last_train_month, 1)
    # If current month was excluded from training, forecast from current_ym onward
    if current_ym in all_months and current_ym not in train_months:
        next_month = _add_months(current_ym, 1)

    working_exp = list(exp_series)
    working_inc = list(inc_series)
    predicted_cashflow_3m: list[dict] = []

    first_pred = 0.0
    first_ci = (0.0, 0.0)
    expected_inc_1 = 0.0

    for step in range(3):
        target_m = _add_months(next_month, step)
        pred_exp = chosen_fn(np.array(working_exp, dtype=float))
        pred_inc = _moving_average_predict(np.array(working_inc, dtype=float))
        margin = max(1.96 * resid_std * np.sqrt(step + 1), pred_exp * 0.08)
        low = max(0.0, pred_exp - margin)
        high = pred_exp + margin
        pred_sav = pred_inc - pred_exp

        if step == 0:
            first_pred = round(pred_exp, 2)
            first_ci = (round(low, 2), round(high, 2))
            expected_inc_1 = round(pred_inc, 2)

        predicted_cashflow_3m.append(
            {
                "month": target_m,
                "predicted_income": round(pred_inc, 2),
                "predicted_expense": round(pred_exp, 2),
                "predicted_savings": round(pred_sav, 2),
                "lower_bound": round(low, 2),
                "upper_bound": round(high, 2),
            }
        )
        historical_vs_predicted.append(
            ForecastPoint(
                month=target_m,
                predicted_expense=round(pred_exp, 2),
                lower_bound=round(low, 2),
                upper_bound=round(high, 2),
                actual_expense=None,
            )
        )
        working_exp.append(pred_exp)
        working_inc.append(pred_inc)

    # Category-wise forecasts
    exp_df = df[(df["type"] == "expense") & (df["month"].isin(train_months))]
    category_forecasts: list[CategoryForecastItem] = []
    if not exp_df.empty:
        cat_groups = exp_df.groupby(["category_id", "category_name", "category_color"])
        for (cid, cname, ccolor), g in cat_groups:
            m_series = g.groupby("month")["amount"].sum().reindex(train_months, fill_value=0.0).to_numpy(dtype=float)
            hist_avg = float(np.mean(m_series))
            if np.count_nonzero(m_series) < 2:
                continue
            pred_c = _moving_average_predict(m_series)
            std_c = float(np.std(m_series))
            margin_c = max(1.645 * std_c, pred_c * 0.1)
            if pred_c > hist_avg * 1.07:
                trend = "increasing"
            elif pred_c < hist_avg * 0.93:
                trend = "decreasing"
            else:
                trend = "stable"

            category_forecasts.append(
                CategoryForecastItem(
                    category_id=int(cid),
                    category_name=str(cname),
                    category_color=str(ccolor),
                    historical_avg=round(hist_avg, 2),
                    predicted_next_month=round(pred_c, 2),
                    lower_bound=round(max(0.0, pred_c - margin_c), 2),
                    upper_bound=round(pred_c + margin_c, 2),
                    trend_direction=trend,
                )
            )
        category_forecasts.sort(key=lambda x: x.predicted_next_month, reverse=True)

    return ForecastResponse(
        sufficient_data=True,
        months_available=len(train_months),
        message=(
            f"Evaluated 3 candidate forecasting models across {len(train_months)} completed months; "
            f"selected '{best_name}' based on lowest walk-forward RMSE."
        ),
        selected_model=best_name,
        model_metrics=model_metrics,
        next_month=next_month,
        predicted_next_month_expense=first_pred,
        confidence_interval_95=first_ci,
        expected_monthly_income=expected_inc_1,
        expected_monthly_savings=round(expected_inc_1 - first_pred, 2),
        predicted_cashflow_3m=predicted_cashflow_3m,
        historical_vs_predicted=historical_vs_predicted,
        category_forecasts=category_forecasts,
        accuracy_tracker=accuracy_tracker,
    )
