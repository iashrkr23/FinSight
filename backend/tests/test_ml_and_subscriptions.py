from datetime import datetime, timedelta, timezone

from tests.conftest import register_and_get_headers


def test_anomaly_detection_forecasting_and_subscriptions(client):
    # Use demo-login which seeds 9 months of realistic data including anomalies & subscriptions
    r_demo = client.post("/api/v1/auth/demo-login")
    assert r_demo.status_code == 200
    headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}

    # 1. Anomaly detection
    r_anom = client.get("/api/v1/ml/anomalies", headers=headers)
    assert r_anom.status_code == 200
    anom_data = r_anom.json()
    assert anom_data["scanned_transactions"] > 20
    assert len(anom_data["anomalies"]) >= 2

    kinds = {a["anomaly_kind"] for a in anom_data["anomalies"]}
    assert "potential_duplicate" in kinds or "category_spike" in kinds

    # Confirm/Dismiss action works
    first_id = anom_data["anomalies"][0]["insight_id"]
    r_act = client.post(
        f"/api/v1/ml/anomalies/{first_id}/action",
        headers=headers,
        json={"action": "confirm"},
    )
    assert r_act.status_code == 200
    assert r_act.json()["status"] == "confirmed"

    # 2. Forecasting engine
    r_fc = client.get("/api/v1/ml/forecast", headers=headers)
    assert r_fc.status_code == 200
    fc = r_fc.json()
    assert fc["sufficient_data"] is True
    assert fc["months_available"] >= 6
    assert len(fc["model_metrics"]) == 3
    assert fc["predicted_next_month_expense"] > 0
    low, high = fc["confidence_interval_95"]
    assert low <= fc["predicted_next_month_expense"] <= high

    # 3. Subscription detection
    r_sub = client.post("/api/v1/subscriptions/detect", headers=headers)
    assert r_sub.status_code == 200
    sub_data = r_sub.json()
    merchants = {s["merchant"] for s in sub_data["subscriptions"]}
    assert "Netflix India" in merchants
    assert sub_data["total_monthly_cost"] > 0


def test_forecast_refuses_insufficient_history(client):
    headers, _ = register_and_get_headers(client, "short@example.in", "Short History")
    cats = client.get("/api/v1/categories", headers=headers).json()
    food = next(c for c in cats if c["slug"] == "food")

    client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 1000,
            "type": "expense",
            "category_id": food["id"],
            "merchant": "Swiggy",
            "transaction_at": (datetime.now(timezone.utc) - timedelta(days=5)).isoformat(),
            "payment_method": "UPI",
        },
    )

    r_fc = client.get("/api/v1/ml/forecast", headers=headers)
    assert r_fc.status_code == 200
    fc = r_fc.json()
    assert fc["sufficient_data"] is False
    assert fc["predicted_next_month_expense"] is None
