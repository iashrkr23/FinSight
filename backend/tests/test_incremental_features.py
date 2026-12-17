from datetime import date, datetime, timedelta, timezone

from tests.conftest import register_and_get_headers


def test_financial_health_score_and_forecast_accuracy(client):
    # Empty user gets 0 score with guidance
    headers_empty, _ = register_and_get_headers(client, "hs_empty@example.in", "Empty HS")
    r_empty = client.get("/api/v1/analytics/health-score", headers=headers_empty)
    assert r_empty.status_code == 200
    assert r_empty.json()["has_data"] is False
    assert r_empty.json()["total_score"] == 0.0

    # Demo user gets full 4-component breakdown & forecast accuracy tracker
    r_demo = client.post("/api/v1/auth/demo-login")
    headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}

    r_hs = client.get("/api/v1/analytics/health-score", headers=headers)
    assert r_hs.status_code == 200
    hs = r_hs.json()
    assert hs["has_data"] is True
    assert 0.0 <= hs["total_score"] <= 100.0
    assert len(hs["components"]) == 4
    assert {c["key"] for c in hs["components"]} == {
        "savings_rate",
        "budget_adherence",
        "expense_stability",
        "goal_progress",
    }

    r_acc = client.get("/api/v1/ml/forecast/accuracy", headers=headers)
    assert r_acc.status_code == 200
    acc = r_acc.json()
    assert acc["sufficient_data"] is True
    assert acc["evaluated_months_count"] >= 3
    assert acc["overall_mae"] >= 0
    assert acc["overall_rmse"] >= 0
    assert len(acc["records"]) == acc["evaluated_months_count"]


def test_smart_categorization_and_learning_isolation(client):
    headers_a, _ = register_and_get_headers(client, "cat_a@example.in", "Cat A")
    headers_b, _ = register_and_get_headers(client, "cat_b@example.in", "Cat B")

    cats = client.get("/api/v1/categories", headers=headers_a).json()
    food = next(c for c in cats if c["slug"] == "food")
    shopping = next(c for c in cats if c["slug"] == "shopping")

    # Heuristic match on Indian merchant
    r_s1 = client.post(
        "/api/v1/categories/suggest",
        headers=headers_a,
        json={"merchant": "Swiggy Instamart", "type": "expense"},
    )
    assert r_s1.status_code == 200
    assert r_s1.json()["category_id"] is not None

    # User A teaches custom override: "Swiggy" -> Shopping
    r_learn = client.post(
        "/api/v1/categories/learn",
        headers=headers_a,
        json={"merchant": "Swiggy", "category_id": shopping["id"], "type": "expense"},
    )
    assert r_learn.status_code == 200
    assert r_learn.json()["category_id"] == shopping["id"]

    # Subsequent suggestion for User A respects learned rule
    r_s2 = client.post(
        "/api/v1/categories/suggest",
        headers=headers_a,
        json={"merchant": "Swiggy", "type": "expense"},
    )
    assert r_s2.json()["category_id"] == shopping["id"]
    assert r_s2.json()["source"] == "learned_rule"

    # User B must NOT be affected by User A's learned rule
    r_sb = client.post(
        "/api/v1/categories/suggest",
        headers=headers_b,
        json={"merchant": "Swiggy", "type": "expense"},
    )
    assert r_sb.json()["category_id"] == food["id"]
    assert r_sb.json()["source"] == "keyword_heuristic"


def test_transaction_splitting_decimal_consistency_and_isolation(client):
    headers_a, _ = register_and_get_headers(client, "split_a@example.in", "Split A")
    headers_b, _ = register_and_get_headers(client, "split_b@example.in", "Split B")

    cats = client.get("/api/v1/categories", headers=headers_a).json()
    groceries = next(c for c in cats if c["slug"] == "groceries")
    shopping = next(c for c in cats if c["slug"] == "shopping")
    food = next(c for c in cats if c["slug"] == "food")

    now = datetime.now(timezone.utc)
    month_str = now.strftime("%Y-%m")

    # Create ₹100.10 transaction initially under Groceries
    r_tx = client.post(
        "/api/v1/transactions",
        headers=headers_a,
        json={
            "amount": 100.10,
            "type": "expense",
            "category_id": groceries["id"],
            "merchant": "DMart Hypermarket",
            "transaction_at": now.isoformat(),
            "payment_method": "UPI",
        },
    )
    assert r_tx.status_code == 201
    tx_id = r_tx.json()["id"]

    # Reject imbalanced split (100.09 != 100.10)
    r_bad = client.post(
        f"/api/v1/transactions/{tx_id}/splits",
        headers=headers_a,
        json={
            "splits": [
                {"category_id": groceries["id"], "amount": 60.05},
                {"category_id": shopping["id"], "amount": 40.04},
            ]
        },
    )
    assert r_bad.status_code == 400

    # User B cannot split User A's transaction
    r_iso = client.post(
        f"/api/v1/transactions/{tx_id}/splits",
        headers=headers_b,
        json={
            "splits": [
                {"category_id": groceries["id"], "amount": 60.05},
                {"category_id": shopping["id"], "amount": 40.05},
            ]
        },
    )
    assert r_iso.status_code == 404

    # Valid split: 60.05 Groceries + 40.05 Shopping = 100.10
    r_ok = client.post(
        f"/api/v1/transactions/{tx_id}/splits",
        headers=headers_a,
        json={
            "splits": [
                {"category_id": groceries["id"], "amount": 60.05, "notes": "Produce"},
                {"category_id": shopping["id"], "amount": 40.05, "notes": "Cookware"},
            ]
        },
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["is_split"] is True
    assert len(r_ok.json()["splits"]) == 2

    # Changing total amount while split exists is blocked for data consistency
    r_edit = client.patch(
        f"/api/v1/transactions/{tx_id}",
        headers=headers_a,
        json={"amount": 200.00},
    )
    assert r_edit.status_code == 400

    # Analytics & Budgets allocate split amounts accurately without double counting
    client.post(
        "/api/v1/budgets",
        headers=headers_a,
        json={"category_id": shopping["id"], "month": month_str, "limit_amount": 100},
    )
    r_b = client.get(f"/api/v1/budgets?month={month_str}", headers=headers_a)
    assert r_b.json()[0]["spent_amount"] == 40.05

    r_dash = client.get(f"/api/v1/analytics/dashboard?month={month_str}", headers=headers_a)
    breakdown = {c["category_id"]: c["amount"] for c in r_dash.json()["category_breakdown"]}
    assert breakdown[groceries["id"]] == 60.05
    assert breakdown[shopping["id"]] == 40.05
    assert food["id"] not in breakdown

    # Clearing splits restores single-category behavior
    r_clr = client.delete(f"/api/v1/transactions/{tx_id}/splits", headers=headers_a)
    assert r_clr.status_code == 200
    assert r_clr.json()["is_split"] is False


def test_pdf_report_notifications_and_financial_calendar(client):
    r_demo = client.post("/api/v1/auth/demo-login")
    headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}
    headers_other, _ = register_and_get_headers(client, "other_cal@example.in", "Other")

    # 1. Monthly PDF Report
    r_pdf = client.get("/api/v1/reports/monthly-pdf", headers=headers)
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF-")
    assert len(r_pdf.content) > 1500

    # Unauthenticated PDF rejected
    assert client.get("/api/v1/reports/monthly-pdf").status_code == 401

    # 2. Notification Center
    r_notif = client.get("/api/v1/notifications", headers=headers)
    assert r_notif.status_code == 200
    notif_data = r_notif.json()
    assert notif_data["total_count"] >= 1
    first_id = notif_data["notifications"][0]["id"]

    # Other user cannot mark/dismiss demo user's notification
    assert client.post(f"/api/v1/notifications/{first_id}/read", headers=headers_other).status_code == 404

    r_read = client.post(f"/api/v1/notifications/{first_id}/read", headers=headers)
    assert r_read.status_code == 200
    assert r_read.json()["is_read"] is True

    r_dismiss = client.post(f"/api/v1/notifications/{first_id}/dismiss", headers=headers)
    assert r_dismiss.status_code == 204

    # 3. Financial Calendar (including goal deadline)
    target_d = date.today() + timedelta(days=10)
    client.post(
        "/api/v1/goals",
        headers=headers,
        json={
            "name": "Calendar Milestone",
            "target_amount": 50000,
            "current_amount": 10000,
            "target_date": target_d.isoformat(),
        },
    )
    ym = target_d.strftime("%Y-%m")
    r_cal = client.get(f"/api/v1/analytics/calendar?month={ym}", headers=headers)
    assert r_cal.status_code == 200
    cal = r_cal.json()
    ev_types = {e["event_type"] for e in cal["events"]}
    assert "goal_deadline" in ev_types
    assert cal["summary"]["goal_deadlines_count"] >= 1

    # Other user's calendar is empty
    r_cal_other = client.get(f"/api/v1/analytics/calendar?month={ym}", headers=headers_other)
    assert r_cal_other.status_code == 200
    assert len(r_cal_other.json()["events"]) == 0
