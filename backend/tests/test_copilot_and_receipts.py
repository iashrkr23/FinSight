import io
from PIL import Image, ImageDraw

from app.services.ocr_service import parse_indian_receipt_text


def test_copilot_queries_grounded_in_real_data(client):
    r_demo = client.post("/api/v1/auth/demo-login")
    headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}

    queries = [
        "How much did I spend on food this month?",
        "Compare my expenses with last month",
        "Which category consumes most of my income?",
        "How much can I save if I reduce shopping expenses by 15%?",
        "Can I afford a ₹10,000 purchase based on my current budget?",
        "What are my three biggest spending problems?",
    ]
    for q in queries:
        r = client.post("/api/v1/copilot/query", headers=headers, json={"question": q})
        assert r.status_code == 200, f"Failed on query: {q}"
        data = r.json()
        assert len(data["tools_used"]) >= 1
        assert len(data["answer"]) > 20
        assert "₹" in data["answer"]


def test_indian_receipt_parser_and_upload_validation(client):
    sample_text = """
    THIRD WAVE COFFEE ROASTERS
    GSTIN: 29AABCT1234F1Z5
    Date: 14/11/2026
    Cold Brew Coffee    2    360.00
    Avocado Toast            280.00
    CGST 2.5%                 16.00
    SGST 2.5%                 16.00
    Grand Total         Rs. 672.00
    """
    parsed = parse_indian_receipt_text(sample_text)
    assert parsed["merchant"] == "THIRD WAVE COFFEE ROASTERS"
    assert parsed["date"] == "2026-11-14"
    assert parsed["total"] == 672.00
    assert parsed["suggested_slug"] == "food"
    assert len(parsed["items"]) >= 2

    # Upload invalid file type rejected
    r_demo = client.post("/api/v1/auth/demo-login")
    headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}

    r_bad = client.post(
        "/api/v1/receipts/scan",
        headers=headers,
        files={"file": ("malware.txt", b"not an image", "text/plain")},
    )
    assert r_bad.status_code == 400

    # Upload valid generated PNG receipt
    img = Image.new("RGB", (480, 260), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20), "SWIGGY INSTAMART", fill="black")
    draw.text((20, 60), "Date: 15/11/2026", fill="black")
    draw.text((20, 100), "Milk & Bread   180.00", fill="black")
    draw.text((20, 140), "Grand Total   425.00", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    r_ok = client.post(
        "/api/v1/receipts/scan",
        headers=headers,
        files={"file": ("receipt.png", buf.getvalue(), "image/png")},
    )
    assert r_ok.status_code == 201
    scan_res = r_ok.json()
    assert scan_res["id"] > 0
    assert scan_res["ocr_engine"] in ("rapidocr-onnxruntime", "pytesseract")
