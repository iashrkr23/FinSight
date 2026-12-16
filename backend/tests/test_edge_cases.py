from datetime import date, datetime, timedelta, timezone

from tests.conftest import register_and_get_headers


def test_empty_history_and_negative_balance_edge_cases(client):
    headers, _ = register_and_get_headers(client, "empty@example.in", "Empty User")

    # Empty dashboard
    r_dash = client.get("/api/v1/analytics/dashboard", headers=headers)
    assert r_dash.status_code == 200
    assert r_dash.json()["kpis"]["total_balance"] == 0.0

    # Empty anomalies
    r_anom = client.get("/api/v1/ml/anomalies", headers=headers)
    assert r_anom.status_code == 200
    assert r_anom.json()["anomalies_detected"] == 0

    # Empty subscriptions
    r_sub = client.get("/api/v1/subscriptions", headers=headers)
    assert r_sub.status_code == 200
    assert r_sub.json()["total_monthly_cost"] == 0.0

    # Empty copilot query doesn't crash
    r_cop = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"question": "How much did I spend on food this month?"},
    )
    assert r_cop.status_code == 200
    assert "No expenses recorded" in r_cop.json()["answer"]

    # Negative balance / goal warning when expenses > income
    cats = client.get("/api/v1/categories", headers=headers).json()
    food = next(c for c in cats if c["slug"] == "food")
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 15000,
            "type": "expense",
            "category_id": food["id"],
            "merchant": "Big Dinner",
            "transaction_at": datetime.now(timezone.utc).isoformat(),
            "payment_method": "Credit Card",
        },
    )
    r_dash2 = client.get("/api/v1/analytics/dashboard", headers=headers)
    assert r_dash2.json()["kpis"]["total_balance"] == -15000.0

    r_goal = client.post(
        "/api/v1/goals",
        headers=headers,
        json={
            "name": "Bike Fund",
            "target_amount": 80000,
            "current_amount": 0,
            "target_date": (date.today() + timedelta(days=120)).isoformat(),
        },
    )
    assert r_goal.status_code == 201
    assert r_goal.json()["feasibility_status"] == "at_risk"
    assert r_goal.json()["warning_message"] is not None
