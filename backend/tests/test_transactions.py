from datetime import datetime, timedelta, timezone

from tests.conftest import register_and_get_headers


def test_transaction_crud_filters_pagination_and_csv(client):
    headers, _ = register_and_get_headers(client, "txuser@example.in", "Tx User")
    cats = client.get("/api/v1/categories", headers=headers).json()
    food = next(c for c in cats if c["slug"] == "food")
    salary = next(c for c in cats if c["slug"] == "salary")

    now = datetime.now(timezone.utc)
    # Create income and expenses
    r_inc = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 90000,
            "type": "income",
            "category_id": salary["id"],
            "merchant": "Employer Corp",
            "transaction_at": (now - timedelta(days=5)).isoformat(),
            "payment_method": "Bank Transfer",
        },
    )
    assert r_inc.status_code == 201

    # Category mismatch validation
    r_bad = client.post(
        "/api/v1/transactions",
        headers=headers,
        json={
            "amount": 500,
            "type": "expense",
            "category_id": salary["id"],
            "merchant": "Invalid",
            "transaction_at": now.isoformat(),
            "payment_method": "UPI",
        },
    )
    assert r_bad.status_code == 400

    for i in range(5):
        r_exp = client.post(
            "/api/v1/transactions",
            headers=headers,
            json={
                "amount": 500 + i * 100,
                "type": "expense",
                "category_id": food["id"],
                "merchant": f"Zomato Order {i}",
                "transaction_at": (now - timedelta(days=i)).isoformat(),
                "payment_method": "UPI",
            },
        )
        assert r_exp.status_code == 201

    # Paginated list
    r_page = client.get("/api/v1/transactions?page=1&page_size=3&type=expense", headers=headers)
    assert r_page.status_code == 200
    data = r_page.json()
    assert data["total"] == 5
    assert len(data["items"]) == 3
    assert data["total_pages"] == 2
    assert data["summary"]["total_expenses"] == 3500.0

    # Update first item
    tx_id = data["items"][0]["id"]
    r_upd = client.patch(f"/api/v1/transactions/{tx_id}", headers=headers, json={"amount": 1200})
    assert r_upd.status_code == 200
    assert r_upd.json()["amount"] == 1200.0

    # Export CSV
    r_exp_csv = client.get("/api/v1/transactions/export", headers=headers)
    assert r_exp_csv.status_code == 200
    assert "Zomato Order" in r_exp_csv.text

    # Import CSV
    csv_payload = (
        "date,type,category,merchant,description,amount,payment_method,is_recurring\n"
        "2026-10-05 12:00:00,expense,Food & Dining,Swiggy,Lunch,450,UPI,false\n"
        "2026-10-01 10:00:00,income,Salary,TechCorp,Salary,80000,Bank Transfer,true\n"
        "2026-10-02,expense,Shopping,BadRow,-50,UPI,false\n"
    )
    r_imp = client.post(
        "/api/v1/transactions/import",
        headers=headers,
        files={"file": ("import.csv", csv_payload.encode("utf-8"), "text/csv")},
    )
    assert r_imp.status_code == 200
    imp_res = r_imp.json()
    assert imp_res["imported_count"] == 2
    assert imp_res["skipped_count"] == 1
