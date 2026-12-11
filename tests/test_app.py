"""
Automated Test Suite for AI-Based Medicine Expiry Tracker.
Covers expiry date detection, database CRUD, Flask auth/routes,
real OpenCV + EasyOCR extraction on sample packaging images,
search/filtering, and CSV report downloads.
"""

from __future__ import annotations

import csv
import io
import os
import sys
from datetime import date, timedelta

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app import create_app  # noqa: E402
import database  # noqa: E402
from expiry_detector import extract_dates_from_text, get_expiry_status, parse_date_string  # noqa: E402
from generate_samples import generate_all_samples  # noqa: E402
from ocr_engine import process_medicine_image  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_tracker.db"
    upload_dir = tmp_path / "uploads"
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "UPLOAD_FOLDER": str(upload_dir),
            "SECRET_KEY": "test-secret-key",
        }
    )
    with app.test_client() as test_client:
        yield test_client


def _register_and_login(client, username="alice", email="alice@example.com", password="Password123"):
    resp = client.post(
        "/register",
        data={
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    return resp


def test_expiry_date_formats_and_validation():
    assert parse_date_string("08/2027") == date(2027, 8, 31)
    assert parse_date_string("02/28") == date(2028, 2, 29)  # 2028 leap year!
    assert parse_date_string("15/03/2027") == date(2027, 3, 15)
    assert parse_date_string("15-03-2027") == date(2027, 3, 15)
    assert parse_date_string("99/2027") is None
    assert parse_date_string("31/02/2027") is None

    ocr_sample = """
    Paracetamol 500mg Tablets
    B.No: PCM2409A
    MFG: 08/2024
    EXP: 08/2028
    """
    res = extract_dates_from_text(ocr_sample)
    assert res["manufacturing_date"] == "2024-08-31"
    assert res["expiry_date"] == "2028-08-31"
    assert res["confidence"] == "high"
    assert res["needs_verification"] is False


def test_dynamic_expiry_status_categories():
    today = date(2026, 12, 10)
    expired = get_expiry_status("2026-12-01", reference_date=today, soon_days=30)
    assert expired["status"] == "Expired"
    assert expired["color"] == "red"

    soon = get_expiry_status("2026-12-25", reference_date=today, soon_days=30)
    assert soon["status"] == "Expiring Soon"
    assert soon["color"] == "orange"

    safe = get_expiry_status("2027-06-30", reference_date=today, soon_days=30)
    assert safe["status"] == "Safe"
    assert safe["color"] == "green"


def test_auth_registration_login_and_isolation(client):
    _register_and_login(client, "user_one", "one@example.com", "Secret123")

    # Add a medicine as user_one
    future_exp = (date.today() + timedelta(days=90)).isoformat()
    resp = client.post(
        "/medicine/add",
        data={
            "medicine_name": "UserOneMed",
            "manufacturing_date": "2025-01-01",
            "expiry_date": future_exp,
            "batch_number": "U1-100",
        },
        follow_redirects=True,
    )
    assert b"UserOneMed" in resp.data

    # Logout and register user_two
    client.post("/logout", follow_redirects=True)
    _register_and_login(client, "user_two", "two@example.com", "Secret123")
    inv_resp = client.get("/inventory")
    assert b"UserOneMed" not in inv_resp.data


def test_manual_crud_search_filter_and_csv_report(client):
    _register_and_login(client)
    today = date.today()
    exp_past = (today - timedelta(days=10)).isoformat()
    exp_soon = (today + timedelta(days=10)).isoformat()
    exp_safe = (today + timedelta(days=120)).isoformat()

    client.post("/medicine/add", data={"medicine_name": "AlphaExpired", "expiry_date": exp_past, "batch_number": "B1"})
    client.post("/medicine/add", data={"medicine_name": "BetaSoon", "expiry_date": exp_soon, "batch_number": "B2"})
    client.post("/medicine/add", data={"medicine_name": "GammaSafe", "expiry_date": exp_safe, "batch_number": "B3"})

    # Dashboard counts
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"AlphaExpired" in dash.data

    # Search & Filter
    search_resp = client.get("/inventory?q=BetaSoon")
    assert b"BetaSoon" in search_resp.data
    assert b"AlphaExpired" not in search_resp.data

    filter_expired = client.get("/inventory?status=expired")
    assert b"AlphaExpired" in filter_expired.data
    assert b"GammaSafe" not in filter_expired.data

    # Alerts page
    alerts_resp = client.get("/alerts")
    assert b"AlphaExpired" in alerts_resp.data
    assert b"BetaSoon" in alerts_resp.data

    # CSV Report download
    csv_resp = client.get("/reports/download?filter=expired")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    rows = list(csv.reader(io.StringIO(csv_resp.data.decode("utf-8"))))
    assert len(rows) == 2  # Header + 1 expired record
    assert rows[1][1] == "AlphaExpired"
    assert rows[1][5] == "Expired"

    # Edit BetaSoon -> move expiry to safe
    user = database.get_user_by_email("alice@example.com", db_path=client.application.config["DATABASE_PATH"])
    meds = database.get_medicines_by_user(user["user_id"], db_path=client.application.config["DATABASE_PATH"])
    beta = next(m for m in meds if m["medicine_name"] == "BetaSoon")

    edit_resp = client.post(
        f"/medicine/{beta['medicine_id']}/edit",
        data={
            "medicine_name": "BetaUpdated",
            "manufacturing_date": "",
            "expiry_date": exp_safe,
            "batch_number": "B2-NEW",
        },
        follow_redirects=True,
    )
    assert b"BetaUpdated" in edit_resp.data

    # Delete AlphaExpired
    alpha = next(m for m in meds if m["medicine_name"] == "AlphaExpired")
    del_resp = client.post(
        f"/medicine/{alpha['medicine_id']}/delete",
        follow_redirects=True,
    )
    assert b"Medicine record deleted" in del_resp.data


def test_real_ocr_pipeline_and_scan_upload(client):
    sample_paths = generate_all_samples()
    paracetamol_path = sample_paths[0]
    unclear_path = sample_paths[3]

    # Direct OCR check on generated Paracetamol strip (MM/YYYY)
    result = process_medicine_image(paracetamol_path)
    assert "paracetamol" in result["medicine_name"].lower()
    assert result["expiry_date"] == "2028-08-31"
    assert result["manufacturing_date"] == "2024-08-31"
    assert "PCM2409A" in result["batch_number"]

    # Direct OCR check on generated Amoxicillin pack (DD-MM-YYYY)
    amox_res = process_medicine_image(sample_paths[1])
    assert "amoxicillin" in amox_res["medicine_name"].lower()
    assert amox_res["expiry_date"] == "2027-01-15"
    assert amox_res["manufacturing_date"] == "2025-01-15"
    assert "AMX8821" in amox_res["batch_number"]

    # Direct OCR check on generated Cetirizine strip (MM/YY)
    cet_res = process_medicine_image(sample_paths[2])
    assert "cetirizine" in cet_res["medicine_name"].lower()
    assert cet_res["expiry_date"] == "2028-05-31"
    assert cet_res["manufacturing_date"] == "2025-05-31"
    assert "CTZ5501" in cet_res["batch_number"]

    # Unclear image should gracefully flag needs_verification without crashing
    unclear_res = process_medicine_image(unclear_path)
    assert unclear_res["needs_verification"] is True
    assert len(unclear_res["warnings"]) >= 1

    # End-to-end /api/scan + manual correction + /scan/save
    _register_and_login(client, "ocr_tester", "ocr@example.com", "Secret123")
    with open(paracetamol_path, "rb") as img_f:
        scan_resp = client.post(
            "/api/scan",
            data={"image": (img_f, "paracetamol_500mg.png")},
            content_type="multipart/form-data",
        )
    assert scan_resp.status_code == 200
    payload = scan_resp.get_json()
    assert payload["ok"] is True
    assert payload["extracted"]["expiry_date"] == "2028-08-31"

    # Save with user-corrected medicine name
    save_resp = client.post(
        "/scan/save",
        data={
            "medicine_name": "Paracetamol 500mg (Verified)",
            "manufacturing_date": payload["extracted"]["manufacturing_date"],
            "expiry_date": payload["extracted"]["expiry_date"],
            "batch_number": payload["extracted"]["batch_number"],
            "image_path": payload["image_path"],
        },
        follow_redirects=True,
    )
    assert b"Paracetamol 500mg (Verified)" in save_resp.data
