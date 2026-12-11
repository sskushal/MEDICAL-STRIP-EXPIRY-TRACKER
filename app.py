"""
AI-Based Medicine Expiry Tracker Using OCR and Image Processing
Main Flask Application
"""

from __future__ import annotations

import base64
import csv
import io
import os
import re
import secrets
import uuid
from datetime import date
from functools import wraps
from typing import Any, Dict, Optional

from flask import (
    Flask,
    Response,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

import database
from expiry_detector import parse_date_string
from ocr_engine import process_medicine_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
INSTANCE_FOLDER = os.path.join(BASE_DIR, "instance")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}


def _get_or_create_secret_key(instance_dir: str) -> str:
    env_key = os.environ.get("FLASK_SECRET_KEY")
    if env_key:
        return env_key
    os.makedirs(instance_dir, exist_ok=True)
    key_file = os.path.join(instance_dir, ".secret_key")
    if os.path.isfile(key_file):
        with open(key_file, "r", encoding="utf-8") as f:
            val = f.read().strip()
            if val:
                return val
    new_key = secrets.token_hex(32)
    with open(key_file, "w", encoding="utf-8") as f:
        f.write(new_key)
    return new_key


def create_app(test_config: Optional[Dict[str, Any]] = None) -> Flask:
    app = Flask(__name__, instance_path=INSTANCE_FOLDER, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=_get_or_create_secret_key(INSTANCE_FOLDER),
        UPLOAD_FOLDER=UPLOAD_FOLDER,
        DATABASE_PATH=database.DEFAULT_DB_PATH,
        MAX_CONTENT_LENGTH=10 * 1024 * 1024,  # 10 MB upload limit
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(os.path.dirname(app.config["DATABASE_PATH"]), exist_ok=True)
    database.init_db(db_path=app.config["DATABASE_PATH"], seed_demo=True)

    def db_path() -> str:
        return app.config["DATABASE_PATH"]

    def allowed_file(filename: str) -> bool:
        return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

    @app.before_request
    def load_logged_in_user() -> None:
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
            g.alert_summary = {"expired_count": 0, "expiring_soon_count": 0}
        else:
            user = database.get_user_by_id(user_id, db_path=db_path())
            if user is None:
                session.clear()
                g.user = None
                g.alert_summary = {"expired_count": 0, "expiring_soon_count": 0}
            else:
                g.user = user
                soon_days = user.get("alert_days") or 30
                stats = database.get_dashboard_stats(
                    user["user_id"], soon_days=soon_days, db_path=db_path()
                )
                g.alert_summary = {
                    "expired_count": stats["expired_count"],
                    "expiring_soon_count": stats["expiring_soon_count"],
                    "total_alerts": stats["expired_count"] + stats["expiring_soon_count"],
                }

    def login_required(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.user is None:
                flash("Please sign in to access your medicine tracker.", "warning")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped_view

    @app.errorhandler(413)
    def file_too_large(_error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "Image exceeds the 10 MB maximum file size."}), 413
        flash("Uploaded image is too large (maximum 10 MB).", "danger")
        return redirect(url_for("scan"))

    # -------------------- Auth Routes --------------------

    @app.route("/")
    def index():
        if g.user:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            identifier = request.form.get("identifier", "").strip()
            password = request.form.get("password", "")

            if not identifier or not password:
                flash("Please enter your username/email and password.", "danger")
                return render_template("login.html", identifier=identifier)

            user = database.get_user_by_email(identifier, db_path=db_path())
            if user is None:
                user = database.get_user_by_username(identifier, db_path=db_path())

            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Invalid username/email or password.", "danger")
                return render_template("login.html", identifier=identifier)

            session.clear()
            session["user_id"] = user["user_id"]
            flash(f"Welcome back, {user['username']}!", "success")
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        return render_template("login.html", identifier="")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            load_samples = request.form.get("load_samples") == "on"

            errors = []
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username):
                errors.append("Username must be 3–30 characters (letters, numbers, _, ., -).")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                errors.append("Please provide a valid email address.")
            if len(password) < 6:
                errors.append("Password must be at least 6 characters long.")
            if password != confirm_password:
                errors.append("Passwords do not match.")

            if not errors:
                if database.get_user_by_username(username, db_path=db_path()):
                    errors.append("That username is already taken.")
                if database.get_user_by_email(email, db_path=db_path()):
                    errors.append("An account with that email already exists.")

            if errors:
                for err in errors:
                    flash(err, "danger")
                return render_template("register.html", username=username, email=email)

            pw_hash = generate_password_hash(password)
            user_id = database.create_user(username, email, pw_hash, db_path=db_path())
            if load_samples:
                database.seed_sample_medicines(user_id, db_path=db_path())

            session.clear()
            session["user_id"] = user_id
            flash("Account created successfully! Welcome to MedTrack AI.", "success")
            return redirect(url_for("dashboard"))

        return render_template("register.html", username="", email="")

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        session.clear()
        flash("You have been logged out securely.", "info")
        return redirect(url_for("login"))

    # -------------------- Protected Upload Serving --------------------

    @app.route("/uploads/<path:filename>")
    @login_required
    def serve_upload(filename: str):
        normalized = filename.replace("\\", "/").lstrip("/")
        expected_prefix = f"user_{g.user['user_id']}/"
        if not normalized.startswith(expected_prefix):
            abort(403)
        full_dir = os.path.abspath(app.config["UPLOAD_FOLDER"])
        target = os.path.abspath(os.path.join(full_dir, normalized))
        if not target.startswith(full_dir) or not os.path.isfile(target):
            abort(404)
        return send_from_directory(app.config["UPLOAD_FOLDER"], normalized)

    # -------------------- Core Application Pages --------------------

    @app.route("/dashboard")
    @login_required
    def dashboard():
        soon_days = g.user.get("alert_days") or 30
        stats = database.get_dashboard_stats(
            g.user["user_id"], soon_days=soon_days, db_path=db_path()
        )
        return render_template(
            "dashboard.html",
            stats=stats,
            soon_days=soon_days,
            today_str=date.today().isoformat(),
        )

    @app.route("/scan")
    @login_required
    def scan():
        return render_template("scan.html")

    def _save_uploaded_or_camera_image(user_id: int) -> Dict[str, str]:
        """Save uploaded multipart file or base64 camera snapshot for user_id."""
        user_dir = os.path.join(app.config["UPLOAD_FOLDER"], f"user_{user_id}")
        os.makedirs(user_dir, exist_ok=True)

        file = request.files.get("image")
        camera_data = request.form.get("camera_image", "").strip()

        if file and file.filename:
            safe_name = secure_filename(file.filename)
            if not allowed_file(safe_name):
                raise ValueError("Unsupported file format. Please upload JPG, JPEG, or PNG.")
            ext = safe_name.rsplit(".", 1)[1].lower()
            unique_stem = uuid.uuid4().hex[:12]
            rel_path = f"user_{user_id}/{unique_stem}.{ext}"
            abs_path = os.path.join(app.config["UPLOAD_FOLDER"], rel_path)
            file.save(abs_path)

            preview_rel = f"user_{user_id}/{unique_stem}_preprocessed.png"
            preview_abs = os.path.join(app.config["UPLOAD_FOLDER"], preview_rel)
            return {
                "rel_path": rel_path,
                "abs_path": abs_path,
                "preview_rel": preview_rel,
                "preview_abs": preview_abs,
            }

        if camera_data and camera_data.startswith("data:image/"):
            header, b64_payload = camera_data.split(",", 1)
            ext = "png"
            if "jpeg" in header or "jpg" in header:
                ext = "jpg"
            raw_bytes = base64.b64decode(b64_payload)
            unique_stem = uuid.uuid4().hex[:12]
            rel_path = f"user_{user_id}/{unique_stem}.{ext}"
            abs_path = os.path.join(app.config["UPLOAD_FOLDER"], rel_path)
            with open(abs_path, "wb") as f:
                f.write(raw_bytes)

            preview_rel = f"user_{user_id}/{unique_stem}_preprocessed.png"
            preview_abs = os.path.join(app.config["UPLOAD_FOLDER"], preview_rel)
            return {
                "rel_path": rel_path,
                "abs_path": abs_path,
                "preview_rel": preview_rel,
                "preview_abs": preview_abs,
            }

        raise ValueError("Please select an image file or capture a photo with the camera.")

    @app.route("/api/scan", methods=["POST"])
    @login_required
    def api_scan():
        try:
            paths = _save_uploaded_or_camera_image(g.user["user_id"])
            extracted = process_medicine_image(
                paths["abs_path"], preview_path=paths["preview_abs"]
            )
            return jsonify(
                {
                    "ok": True,
                    "image_path": paths["rel_path"],
                    "image_url": url_for("serve_upload", filename=paths["rel_path"]),
                    "preview_url": url_for("serve_upload", filename=paths["preview_rel"]),
                    "extracted": extracted,
                }
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception as exc:
            return jsonify(
                {
                    "ok": False,
                    "error": f"OCR processing failed: {exc}. Please try a clearer image or enter details manually.",
                }
            ), 500

    def _validate_medicine_form(form_data) -> Dict[str, Any]:
        medicine_name = form_data.get("medicine_name", "").strip()
        mfg_raw = form_data.get("manufacturing_date", "").strip()
        exp_raw = form_data.get("expiry_date", "").strip()
        batch_number = form_data.get("batch_number", "").strip()
        notes = form_data.get("notes", "").strip()
        image_path = form_data.get("image_path", "").strip()

        errors = []
        if not medicine_name or len(medicine_name) < 2:
            errors.append("Medicine name is required (at least 2 characters).")

        exp_date = parse_date_string(exp_raw)
        if exp_date is None:
            errors.append(
                "Please enter a valid Expiry Date (e.g., YYYY-MM-DD, DD/MM/YYYY, MM/YYYY, or MM/YY)."
            )

        mfg_date = None
        if mfg_raw:
            mfg_date = parse_date_string(mfg_raw)
            if mfg_date is None:
                errors.append(
                    "Manufacturing Date format is invalid. Use YYYY-MM-DD, DD/MM/YYYY, MM/YYYY, or leave blank."
                )

        if mfg_date and exp_date and mfg_date > exp_date:
            errors.append("Manufacturing date cannot be later than the expiry date.")

        # Prevent tampering with another user's image_path
        if image_path:
            normalized = image_path.replace("\\", "/").lstrip("/")
            if not normalized.startswith(f"user_{g.user['user_id']}/"):
                image_path = ""
            else:
                image_path = normalized

        return {
            "errors": errors,
            "medicine_name": medicine_name,
            "manufacturing_date": mfg_date.isoformat() if mfg_date else "",
            "expiry_date": exp_date.isoformat() if exp_date else "",
            "batch_number": batch_number,
            "notes": notes,
            "image_path": image_path,
        }

    @app.route("/scan/save", methods=["POST"])
    @login_required
    def save_scanned_medicine():
        parsed = _validate_medicine_form(request.form)
        if parsed["errors"]:
            for err in parsed["errors"]:
                flash(err, "danger")
            return redirect(url_for("scan"))

        database.add_medicine(
            user_id=g.user["user_id"],
            medicine_name=parsed["medicine_name"],
            manufacturing_date=parsed["manufacturing_date"],
            expiry_date=parsed["expiry_date"],
            batch_number=parsed["batch_number"],
            image_path=parsed["image_path"],
            notes=parsed["notes"],
            db_path=db_path(),
        )
        flash(f"'{parsed['medicine_name']}' saved to your medicine inventory!", "success")
        return redirect(url_for("inventory"))

    @app.route("/inventory")
    @login_required
    def inventory():
        search_query = request.args.get("q", "").strip()
        status_filter = request.args.get("status", "all").strip().lower()
        soon_days = g.user.get("alert_days") or 30
        medicines = database.get_medicines_by_user(
            g.user["user_id"],
            search_query=search_query,
            status_filter=status_filter,
            soon_days=soon_days,
            db_path=db_path(),
        )
        return render_template(
            "inventory.html",
            medicines=medicines,
            search_query=search_query,
            status_filter=status_filter,
            soon_days=soon_days,
        )

    @app.route("/medicine/add", methods=["POST"])
    @login_required
    def add_medicine_manual():
        parsed = _validate_medicine_form(request.form)
        if parsed["errors"]:
            for err in parsed["errors"]:
                flash(err, "danger")
            return redirect(url_for("inventory"))

        database.add_medicine(
            user_id=g.user["user_id"],
            medicine_name=parsed["medicine_name"],
            manufacturing_date=parsed["manufacturing_date"],
            expiry_date=parsed["expiry_date"],
            batch_number=parsed["batch_number"],
            image_path="",
            notes=parsed["notes"],
            db_path=db_path(),
        )
        flash(f"Added '{parsed['medicine_name']}' to inventory.", "success")
        return redirect(url_for("inventory"))

    @app.route("/medicine/<int:medicine_id>/edit", methods=["POST"])
    @login_required
    def edit_medicine(medicine_id: int):
        existing = database.get_medicine_by_id(
            medicine_id, g.user["user_id"], db_path=db_path()
        )
        if existing is None:
            flash("Medicine record not found.", "danger")
            return redirect(url_for("inventory"))

        parsed = _validate_medicine_form(request.form)
        if parsed["errors"]:
            for err in parsed["errors"]:
                flash(err, "danger")
            return redirect(url_for("inventory"))

        database.update_medicine(
            medicine_id=medicine_id,
            user_id=g.user["user_id"],
            medicine_name=parsed["medicine_name"],
            manufacturing_date=parsed["manufacturing_date"],
            expiry_date=parsed["expiry_date"],
            batch_number=parsed["batch_number"],
            notes=parsed["notes"],
            db_path=db_path(),
        )
        flash(f"Updated '{parsed['medicine_name']}'.", "success")
        next_page = request.form.get("next", "")
        if next_page in ("alerts", "dashboard", "inventory"):
            return redirect(url_for(next_page))
        return redirect(url_for("inventory"))

    @app.route("/medicine/<int:medicine_id>/delete", methods=["POST"])
    @login_required
    def delete_medicine(medicine_id: int):
        img_path = database.delete_medicine(
            medicine_id, g.user["user_id"], db_path=db_path()
        )
        if img_path is None:
            flash("Medicine record not found or unauthorized.", "danger")
        else:
            flash("Medicine record deleted.", "info")
        next_page = request.form.get("next", "")
        if next_page in ("alerts", "dashboard", "inventory"):
            return redirect(url_for(next_page))
        return redirect(url_for("inventory"))

    @app.route("/alerts")
    @login_required
    def alerts():
        soon_days = g.user.get("alert_days") or 30
        stats = database.get_dashboard_stats(
            g.user["user_id"], soon_days=soon_days, db_path=db_path()
        )
        return render_template(
            "alerts.html",
            expired=stats["expired"],
            expiring_soon=stats["expiring_soon"],
            safe_count=stats["safe_count"],
            soon_days=soon_days,
        )

    @app.route("/reports")
    @login_required
    def reports():
        report_filter = request.args.get("filter", "all").strip().lower()
        soon_days = g.user.get("alert_days") or 30
        stats = database.get_dashboard_stats(
            g.user["user_id"], soon_days=soon_days, db_path=db_path()
        )
        filtered = database.get_medicines_by_user(
            g.user["user_id"],
            status_filter=report_filter,
            soon_days=soon_days,
            db_path=db_path(),
        )
        return render_template(
            "reports.html",
            medicines=filtered,
            report_filter=report_filter,
            stats=stats,
            soon_days=soon_days,
            generated_date=date.today().isoformat(),
        )

    @app.route("/reports/download")
    @login_required
    def download_report_csv():
        report_filter = request.args.get("filter", "all").strip().lower()
        if report_filter not in ("all", "expired", "expiring_soon", "safe"):
            report_filter = "all"

        soon_days = g.user.get("alert_days") or 30
        medicines = database.get_medicines_by_user(
            g.user["user_id"],
            status_filter=report_filter,
            soon_days=soon_days,
            db_path=db_path(),
        )

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Medicine ID",
                "Medicine Name",
                "Manufacturing Date",
                "Expiry Date",
                "Batch Number",
                "Status",
                "Days Remaining",
                "Status Detail",
                "Notes",
                "Added On",
            ]
        )
        for m in medicines:
            writer.writerow(
                [
                    m["medicine_id"],
                    m["medicine_name"],
                    m["manufacturing_date"] or "N/A",
                    m["expiry_date"],
                    m["batch_number"] or "N/A",
                    m["status"],
                    m["days_remaining"] if m["days_remaining"] is not None else "N/A",
                    m["status_detail"],
                    m["notes"] or "",
                    m["created_at"],
                ]
            )

        csv_content = output.getvalue()
        filename = f"medicine_expiry_report_{report_filter}_{date.today().isoformat()}.csv"
        return Response(
            csv_content,
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @app.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        if request.method == "POST":
            action = request.form.get("action", "profile")

            if action == "profile":
                username = request.form.get("username", "").strip()
                email = request.form.get("email", "").strip().lower()
                try:
                    alert_days = int(request.form.get("alert_days", 30))
                except ValueError:
                    alert_days = 30

                if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", username):
                    flash("Username must be 3–30 valid characters.", "danger")
                    return redirect(url_for("settings"))
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    flash("Invalid email address.", "danger")
                    return redirect(url_for("settings"))
                if not (1 <= alert_days <= 180):
                    flash("Alert threshold must be between 1 and 180 days.", "danger")
                    return redirect(url_for("settings"))

                existing_u = database.get_user_by_username(username, db_path=db_path())
                if existing_u and existing_u["user_id"] != g.user["user_id"]:
                    flash("Username already in use by another account.", "danger")
                    return redirect(url_for("settings"))
                existing_e = database.get_user_by_email(email, db_path=db_path())
                if existing_e and existing_e["user_id"] != g.user["user_id"]:
                    flash("Email already in use by another account.", "danger")
                    return redirect(url_for("settings"))

                database.update_user_profile(
                    g.user["user_id"], username, email, alert_days, db_path=db_path()
                )
                flash("Profile & alert preferences updated.", "success")
                return redirect(url_for("settings"))

            if action == "password":
                current_pw = request.form.get("current_password", "")
                new_pw = request.form.get("new_password", "")
                confirm_pw = request.form.get("confirm_password", "")

                if not check_password_hash(g.user["password_hash"], current_pw):
                    flash("Current password is incorrect.", "danger")
                    return redirect(url_for("settings"))
                if len(new_pw) < 6:
                    flash("New password must be at least 6 characters.", "danger")
                    return redirect(url_for("settings"))
                if new_pw != confirm_pw:
                    flash("New passwords do not match.", "danger")
                    return redirect(url_for("settings"))

                database.update_user_password(
                    g.user["user_id"], generate_password_hash(new_pw), db_path=db_path()
                )
                flash("Password changed successfully.", "success")
                return redirect(url_for("settings"))

        stats = database.get_dashboard_stats(
            g.user["user_id"], soon_days=g.user.get("alert_days") or 30, db_path=db_path()
        )
        return render_template("settings.html", stats=stats)

    @app.route("/settings/seed-samples", methods=["POST"])
    @login_required
    def seed_samples():
        added = database.seed_sample_medicines(g.user["user_id"], db_path=db_path())
        flash(f"Added {added} sample medicine records for testing.", "success")
        return redirect(url_for("inventory"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
