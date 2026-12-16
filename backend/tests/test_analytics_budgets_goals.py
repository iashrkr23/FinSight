from datetime import date, datetime, timedelta, timezone

from tests.conftest import register_and_get_headers


def test_budgets_alerts_what_if_and_goals(client):
    headers, _ = register_and_get_headers(client, "planner@example.in", "Planner")
    cats = client.get("/api/v1/categories", headers=headers).json()
    food = next(c for c in cats if c["slug"] == "food")
    salary = next(c for c in cats if c["slug"] == "salary")

    now = datetime.now(timezone.utc)
    month_str = now.strftime("%Y-%m")

    # Add income 100,000 and food expenses 9,500
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 100000,
            "type": "income",
            "category_id": salary["id"],
            "merchant": "Salary",
            "transaction_at": now.isoformat(),
            "payment_method": "Bank Transfer",
        },
    )
    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 9500,
            "type": "expense",
            "category_id": food["id"],
            "merchant": "Swiggy",
            "transaction_at": now.isoformat(),
            "payment_method": "UPI",
        },
    )

    # Set budget at 10,000 -> 95% utilized -> high_90 alert
    r_b = client.post(
        "/api/v1/budgets",
        headers=headers,
        json={"category_id": food["id"], "month": month_str, "limit_amount": 10000},
    )
    assert r_b.status_code == 201
    b_item = r_b.json()
    assert b_item["utilization_pct"] == 95.0
    assert b_item["alert_level"] == "high_90"

    # What-If 20% reduction on Food
    r_wi = client.post(
        "/api/v1/budgets/what-if",
        headers=headers,
        json={"category_id": food["id"], "reduction_percent": 20},
    )
    assert r_wi.status_code == 200
    wi = r_wi.json()
    assert wi["current_monthly_spending"] == 9500.0
    assert wi["expected_monthly_savings"] == 1900.0
    assert wi["estimated_annual_savings"] == 22800.0

    # Create Savings Goal and contribute
    r_g = client.post(
        "/api/v1/goals",
        headers=headers,
        json={
            "name": "Laptop Fund",
            "target_amount": 120000,
            "current_amount": 20000,
            "target_date": (date.today() + timedelta(days=180)).isoformat(),
            "priority": "high",
        },
    )
    assert r_g.status_code == 201
    g = r_g.json()
    assert g["feasibility_status"] == "on_track"

    r_contrib = client.post(
        f"/api/v1/goals/{g['id']}/contribute",
        headers=headers,
        json={"amount": 10000},
    )
    assert r_contrib.status_code == 200
    assert r_contrib.json()["current_amount"] == 30000.0
