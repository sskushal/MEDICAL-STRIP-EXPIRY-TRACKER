# AI-Based Medicine Expiry Tracker Using OCR and Image Processing

A full-stack Flask web application (**MedTrack AI**) that helps users scan medicine strips and packaging via image upload or live camera capture, preprocesses packaging photos with **OpenCV**, extracts medicine details and expiry dates using **EasyOCR** (with optional Tesseract fallback) and **Regular Expressions**, stores per-user records in **SQLite**, and provides dynamic expiry alerts, analytics charts, and CSV reports.

---

## Key Features

- **User Authentication**: Secure registration and login with PBKDF2/scrypt password hashing (`werkzeug.security`) and isolated per-user medicine records & uploaded image access.
- **Image Upload & Live Camera Capture**: Supports `JPG`, `JPEG`, and `PNG` uploads (drag-and-drop) plus live camera snapshot capture (`MediaDevices.getUserMedia`).
- **OpenCV Image Preprocessing**:
  - Automatic upscaling for fine blister-pack print
  - Grayscale conversion
  - Non-Local Means denoising (`cv2.fastNlMeansDenoising`)
  - Contrast enhancement via CLAHE
  - Adaptive Gaussian & Otsu thresholding + sharpening
- **OCR & Regex Date Extraction**:
  - Extracts **Medicine Name**, **Manufacturing Date (MFG)**, **Expiry Date (EXP)**, and **Batch Number**
  - Supports `MM/YYYY`, `MM/YY`, `DD/MM/YYYY`, `DD-MM-YYYY`, `YYYY-MM-DD`, and month-name formats
  - Normalizes extracted dates to `YYYY-MM-DD` and validates calendar dates
  - Flags uncertain results and provides clickable date candidates so the user can verify or correct fields before saving
- **Dynamic Dashboard & Alerts**:
  - Live SQLite metrics: Total, Expired (Red), Expiring Soon within 30 days (Orange), Safe (Green)
  - Interactive Chart.js Doughnut and Bar charts
  - Dedicated Expiry Alerts page with customizable alert window in Settings
- **Medicine Management & CSV Reports**:
  - Manual add, edit, delete, search by name/batch, filter by status, and image modal viewer
  - Printable reports and one-click CSV export (`/reports/download`)

---

## Project Structure

```text
medicine_expiry_tracker/
├── app.py                  # Flask routes, auth, API endpoints, CSV export
├── database.py             # SQLite schema, CRUD, dashboard aggregations, sample seeder
├── ocr_engine.py           # OpenCV preprocessing + EasyOCR/Tesseract extraction
├── expiry_detector.py      # Regex date parser, validator, dynamic status evaluator
├── generate_samples.py     # Generates sample medicine strip images for testing
├── requirements.txt        # Python dependencies
├── README.md
├── uploads/                # Per-user uploaded & preprocessed images (protected)
├── instance/               # SQLite database (medicine_tracker.db)
├── templates/              # Bootstrap 5 Jinja2 HTML templates
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── scan.html
│   ├── inventory.html
│   ├── alerts.html
│   ├── reports.html
│   └── settings.html
├── static/
│   ├── css/style.css
│   ├── js/app.js
│   ├── js/scan.js
│   └── images/samples/     # Sample test medicine strip images
└── tests/
    └── test_app.py         # Automated pytest suite
```
<img width="938" height="436" alt="image" src="https://github.com/user-attachments/assets/e9d953d5-17fa-4d0d-8fc1-8edd4b4f1ea8" />

---
<img width="940" height="440" alt="image" src="https://github.com/user-attachments/assets/eaaed996-2e71-4588-bf1e-b067bad7cf9a" />

## Installation & Setup (Terminal or VS Code)

### 1. Open Project Folder
In VS Code (`Terminal -> New Terminal`) or PowerShell:
```powershell
cd "medicine_expiry_tracker"
```

### 2. Create & Activate a Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(On macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate`)*

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```
> **Note:** EasyOCR uses PyTorch and downloads its English detection/recognition weights (~100 MB) automatically on the very first OCR scan. Make sure you have internet access on the first run; subsequent scans run offline.

### 4. Generate Sample Medicine Strip Images (Optional)
Pre-generated sample images are included in `static/images/samples/`. You can regenerate them anytime:
```powershell
python generate_samples.py
```

### 5. Run the Flask Application
```powershell
python app.py
```
Then open your browser and visit:
**`http://127.0.0.1:5000`**

---

## Demo Account & Testing

### Quick Demo Login
On first startup, the database automatically creates a demo user with sample medicine records covering **Expired**, **Expiring Soon**, and **Safe** statuses:
- **Email:** `demo@medtrack.ai`
- **Password:** `Demo@123`

You can also register a new account on `/register` (with an option to pre-load sample records) or test OCR scanning using the sample strip buttons on `/scan`.

### Run Automated Tests
```powershell
pytest -v
```
