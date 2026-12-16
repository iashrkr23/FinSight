from datetime import datetime, timezone

from tests.conftest import register_and_get_headers


def test_register_login_and_protected_route(client):
    # Unauthenticated request must fail
    r_unauth = client.get("/api/v1/transactions")
    assert r_unauth.status_code == 401

    headers, user = register_and_get_headers(client, "priya@example.in", "Priya Nair")
    assert user["email"] == "priya@example.in"

    # Duplicate email rejected
    r_dup = client.post(
        "/api/v1/auth/register",
        json={"email": "priya@example.in", "full_name": "Priya 2", "password": "Password@123"},
    )
    assert r_dup.status_code == 409

    # Login succeeds
    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "priya@example.in", "password": "StrongPass@123"},
    )
    assert r_login.status_code == 200
    assert "access_token" in r_login.json()

    # Wrong password rejected
    r_bad = client.post(
        "/api/v1/auth/login",
        json={"email": "priya@example.in", "password": "WrongPassword"},
    )
    assert r_bad.status_code == 401

    # Preferences initialized with INR
    r_pref = client.get("/api/v1/preferences", headers=headers)
    assert r_pref.status_code == 200
    assert r_pref.json()["currency"] == "INR"
    assert r_pref.json()["currency_symbol"] == "₹"


def test_user_data_isolation(client):
    headers_a, _ = register_and_get_headers(client, "user_a@example.in", "User A")
    headers_b, _ = register_and_get_headers(client, "user_b@example.in", "User B")

    cats = client.get("/api/v1/categories", headers=headers_a).json()
    food_cat = next(c for c in cats if c["slug"] == "food")

    r_create = client.post(
        "/api/v1/transactions",
        headers=headers_a,
        json={
            "amount": 1250.0,
            "type": "expense",
            "category_id": food_cat["id"],
            "merchant": "Swiggy",
            "transaction_at": datetime.now(timezone.utc).isoformat(),
            "payment_method": "UPI",
        },
    )
    assert r_create.status_code == 201
    tx_id = r_create.json()["id"]

    # User B cannot list, view, edit, or delete User A's transaction
    r_list_b = client.get("/api/v1/transactions", headers=headers_b)
    assert r_list_b.status_code == 200
    assert r_list_b.json()["total"] == 0

    assert client.get(f"/api/v1/transactions/{tx_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(f"/api/v1/transactions/{tx_id}", headers=headers_b, json={"amount": 100}).status_code
        == 404
    )
    assert client.delete(f"/api/v1/transactions/{tx_id}", headers=headers_b).status_code == 404
