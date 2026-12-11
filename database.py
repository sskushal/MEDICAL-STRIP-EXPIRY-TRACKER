"""
SQLite Database Layer for AI-Based Medicine Expiry Tracker.

Tables:
- Users (user_id, username, email, password_hash, alert_days, created_at)
- Medicines (medicine_id, user_id, medicine_name, manufacturing_date, expiry_date, batch_number, image_path, notes, created_at)
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from werkzeug.security import generate_password_hash

from expiry_detector import get_expiry_status

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "instance", "medicine_tracker.db")


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Create a SQLite connection with row_factory and foreign keys enabled."""
    target_path = db_path or DEFAULT_DB_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[str] = None, seed_demo: bool = True) -> None:
    """Initialize SQLite schema and optionally seed a demo user with sample records."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS Users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                alert_days INTEGER NOT NULL DEFAULT 30,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS Medicines (
                medicine_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                medicine_name TEXT NOT NULL,
                manufacturing_date TEXT,
                expiry_date TEXT NOT NULL,
                batch_number TEXT,
                image_path TEXT,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES Users (user_id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_medicines_user_id ON Medicines(user_id);
            CREATE INDEX IF NOT EXISTS idx_medicines_expiry_date ON Medicines(expiry_date);
            """
        )
        conn.commit()

        if seed_demo:
            existing = conn.execute(
                "SELECT user_id FROM Users WHERE email = ?", ("demo@medtrack.ai",)
            ).fetchone()
            if existing is None:
                cur = conn.execute(
                    "INSERT INTO Users (username, email, password_hash, alert_days) VALUES (?, ?, ?, ?)",
                    (
                        "demo_user",
                        "demo@medtrack.ai",
                        generate_password_hash("Demo@123"),
                        30,
                    ),
                )
                demo_user_id = cur.lastrowid
                conn.commit()
                if demo_user_id:
                    seed_sample_medicines(demo_user_id, db_path=db_path)
    finally:
        conn.close()


# -------------------- User Operations --------------------

def create_user(
    username: str,
    email: str,
    password_hash: str,
    db_path: Optional[str] = None,
) -> int:
    """Insert a new user and return user_id."""
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            "INSERT INTO Users (username, email, password_hash) VALUES (?, ?, ?)",
            (username.strip(), email.strip().lower(), password_hash),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_user_by_email(email: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM Users WHERE LOWER(email) = LOWER(?)", (email.strip(),)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_username(username: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM Users WHERE LOWER(username) = LOWER(?)", (username.strip(),)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_by_id(user_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM Users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_user_profile(
    user_id: int,
    username: str,
    email: str,
    alert_days: int = 30,
    db_path: Optional[str] = None,
) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            "UPDATE Users SET username = ?, email = ?, alert_days = ? WHERE user_id = ?",
            (username.strip(), email.strip().lower(), int(alert_days), user_id),
        )
        conn.commit()
    finally:
        conn.close()


def update_user_password(
    user_id: int, password_hash: str, db_path: Optional[str] = None
) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            "UPDATE Users SET password_hash = ? WHERE user_id = ?",
            (password_hash, user_id),
        )
        conn.commit()
    finally:
        conn.close()


# -------------------- Medicine Operations --------------------

def add_medicine(
    user_id: int,
    medicine_name: str,
    manufacturing_date: str,
    expiry_date: str,
    batch_number: str = "",
    image_path: str = "",
    notes: str = "",
    db_path: Optional[str] = None,
) -> int:
    """Create a new medicine record and return its medicine_id."""
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO Medicines (
                user_id, medicine_name, manufacturing_date, expiry_date,
                batch_number, image_path, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                medicine_name.strip(),
                manufacturing_date.strip() if manufacturing_date else "",
                expiry_date.strip(),
                batch_number.strip() if batch_number else "",
                image_path.strip() if image_path else "",
                notes.strip() if notes else "",
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def _enrich_medicine(row: sqlite3.Row, soon_days: int = 30) -> Dict[str, Any]:
    """Attach dynamic expiry status metadata to a medicine record."""
    item = dict(row)
    status_info = get_expiry_status(item["expiry_date"], soon_days=soon_days)
    item["status"] = status_info["status"]
    item["badge"] = status_info["badge"]
    item["color"] = status_info["color"]
    item["days_remaining"] = status_info["days_remaining"]
    item["status_detail"] = status_info["detail"]
    return item


def get_medicines_by_user(
    user_id: int,
    search_query: str = "",
    status_filter: str = "all",
    soon_days: int = 30,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch user's medicines filtered by search query and dynamic expiry status."""
    conn = get_connection(db_path)
    try:
        query = "SELECT * FROM Medicines WHERE user_id = ?"
        params: List[Any] = [user_id]
        if search_query and search_query.strip():
            like = f"%{search_query.strip()}%"
            query += " AND (medicine_name LIKE ? OR batch_number LIKE ? OR notes LIKE ?)"
            params.extend([like, like, like])
        query += " ORDER BY expiry_date ASC, created_at DESC"

        rows = conn.execute(query, params).fetchall()
        enriched = [_enrich_medicine(r, soon_days=soon_days) for r in rows]

        normalized_filter = (status_filter or "all").strip().lower()
        if normalized_filter == "expired":
            return [m for m in enriched if m["status"] == "Expired"]
        if normalized_filter in ("expiring_soon", "expiring soon", "soon"):
            return [m for m in enriched if m["status"] == "Expiring Soon"]
        if normalized_filter == "safe":
            return [m for m in enriched if m["status"] == "Safe"]
        return enriched
    finally:
        conn.close()


def get_medicine_by_id(
    medicine_id: int,
    user_id: int,
    soon_days: int = 30,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM Medicines WHERE medicine_id = ? AND user_id = ?",
            (medicine_id, user_id),
        ).fetchone()
        return _enrich_medicine(row, soon_days=soon_days) if row else None
    finally:
        conn.close()


def update_medicine(
    medicine_id: int,
    user_id: int,
    medicine_name: str,
    manufacturing_date: str,
    expiry_date: str,
    batch_number: str = "",
    notes: str = "",
    db_path: Optional[str] = None,
) -> bool:
    conn = get_connection(db_path)
    try:
        cur = conn.execute(
            """
            UPDATE Medicines
            SET medicine_name = ?, manufacturing_date = ?, expiry_date = ?,
                batch_number = ?, notes = ?
            WHERE medicine_id = ? AND user_id = ?
            """,
            (
                medicine_name.strip(),
                manufacturing_date.strip() if manufacturing_date else "",
                expiry_date.strip(),
                batch_number.strip() if batch_number else "",
                notes.strip() if notes else "",
                medicine_id,
                user_id,
            ),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_medicine(
    medicine_id: int, user_id: int, db_path: Optional[str] = None
) -> Optional[str]:
    """Delete medicine record owned by user_id and return image_path if any."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT image_path FROM Medicines WHERE medicine_id = ? AND user_id = ?",
            (medicine_id, user_id),
        ).fetchone()
        if row is None:
            return None
        image_path = row["image_path"]
        conn.execute(
            "DELETE FROM Medicines WHERE medicine_id = ? AND user_id = ?",
            (medicine_id, user_id),
        )
        conn.commit()
        return image_path or ""
    finally:
        conn.close()


def get_dashboard_stats(
    user_id: int, soon_days: int = 30, db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Compute live dashboard statistics and chart breakdown from SQLite."""
    medicines = get_medicines_by_user(user_id, soon_days=soon_days, db_path=db_path)
    expired = [m for m in medicines if m["status"] == "Expired"]
    expiring_soon = [m for m in medicines if m["status"] == "Expiring Soon"]
    safe = [m for m in medicines if m["status"] == "Safe"]

    # Monthly timeline bucket counts for chart (Overdue, <=30d, 31-90d, 91-180d, >180d)
    buckets = {
        "Expired": len(expired),
        "0-30 Days": len(expiring_soon),
        "31-90 Days": sum(
            1 for m in safe if m["days_remaining"] is not None and m["days_remaining"] <= 90
        ),
        "91-180 Days": sum(
            1 for m in safe if m["days_remaining"] is not None and 90 < m["days_remaining"] <= 180
        ),
        "180+ Days": sum(
            1 for m in safe if m["days_remaining"] is not None and m["days_remaining"] > 180
        ),
    }

    return {
        "total": len(medicines),
        "expired_count": len(expired),
        "expiring_soon_count": len(expiring_soon),
        "safe_count": len(safe),
        "expired": expired,
        "expiring_soon": expiring_soon,
        "safe": safe,
        "all_medicines": medicines,
        "buckets": buckets,
    }


def seed_sample_medicines(user_id: int, db_path: Optional[str] = None) -> int:
    """
    Insert realistic sample medicine records covering Expired, Expiring Soon, and Safe statuses
    relative to today's date so the user can test dashboard, alerts, filtering, and CSV reports.
    """
    today = date.today()
    samples = [
        (
            "Paracetamol 500mg Tablets",
            (today - timedelta(days=760)).isoformat(),
            (today - timedelta(days=25)).isoformat(),
            "PCM-2409A",
            "Pain relief & fever reducer",
        ),
        (
            "Amoxicillin 250mg Capsules",
            (today - timedelta(days=720)).isoformat(),
            (today + timedelta(days=9)).isoformat(),
            "AMX-2501B",
            "Antibiotic course (finish before expiry)",
        ),
        (
            "Cetirizine 10mg Tablets",
            (today - timedelta(days=540)).isoformat(),
            (today + timedelta(days=21)).isoformat(),
            "CTZ-8842",
            "Antihistamine for allergies",
        ),
        (
            "Azithromycin 500mg Strip",
            (today - timedelta(days=365)).isoformat(),
            (today + timedelta(days=145)).isoformat(),
            "AZM-500X",
            "Antibiotic tablets",
        ),
        (
            "Vitamin D3 60000 IU",
            (today - timedelta(days=180)).isoformat(),
            (today + timedelta(days=420)).isoformat(),
            "VTD-9910",
            "Weekly supplement",
        ),
        (
            "Ibuprofen 400mg Tablets",
            (today - timedelta(days=800)).isoformat(),
            (today - timedelta(days=60)).isoformat(),
            "IBU-400K",
            "Anti-inflammatory",
        ),
    ]

    conn = get_connection(db_path)
    try:
        for name, mfg, exp, batch, notes in samples:
            conn.execute(
                """
                INSERT INTO Medicines (
                    user_id, medicine_name, manufacturing_date, expiry_date,
                    batch_number, image_path, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, name, mfg, exp, batch, "", notes),
            )
        conn.commit()
        return len(samples)
    finally:
        conn.close()
