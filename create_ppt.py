from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

BLUE = RGBColor(0x02, 0x84, 0xC7)
DARK_BLUE = RGBColor(0x03, 0x69, 0xA1)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
ORANGE = RGBColor(0xEA, 0x58, 0x0C)
RED = RGBColor(0xDC, 0x26, 0x26)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x0F, 0x17, 0x2A)
LIGHT = RGBColor(0xF4, 0xF8, 0xFB)
GRAY = RGBColor(0x64, 0x74, 0x8B)

def add_slide(layout=6):
    return prs.slides.add_slide(prs.slide_layouts[layout])

def add_rect(slide, left, top, width, height, fill, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    shape.shadow.inherit = False
    return shape

def add_text(slide, left, top, width, height, text, size=18, color=DARK, bold=False, align=PP_ALIGN.LEFT, font="Inter"):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font
    return tb

def add_bullet(slide, left, top, width, height, items, size=16, color=DARK, bullet_color=BLUE, space_after=6):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        run = p.add_run()
        run.text = "▪  " + item
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = "Inter"
        # bullet color via XML
        pPr = p._pPr if p._pPr is not None else p.get_or_add_pPr()
        buClr = pPr.makeelement(qn('a:buClr'), {})
        srgb = pPr.makeelement(qn('a:srgbClr'), {'val': '%02X%02X%02X' % (bullet_color[0], bullet_color[1], bullet_color[2])})
        buClr.append(srgb)
        pPr.append(buClr)
        buSzPct = pPr.makeelement(qn('a:buSzPct'), {'val': '80000'})
        pPr.append(buSzPct)
        buFont = pPr.makeelement(qn('a:buFont'), {'typeface': 'Arial'})
        pPr.append(buFont)
        buChar = pPr.makeelement(qn('a:buChar'), {'char': '•'})
        pPr.append(buChar)
    return tb

def header(slide, title, subtitle=None):
    add_rect(slide, 0, 0, prs.slide_width, Inches(1.1), BLUE)
    add_rect(slide, 0, Inches(1.1), prs.slide_width, Inches(0.08), GREEN)
    add_text(slide, Inches(0.5), Inches(0.15), Inches(12), Inches(0.7), title, size=32, color=WHITE, bold=True)
    if subtitle:
        add_text(slide, Inches(0.5), Inches(0.75), Inches(12), Inches(0.4), subtitle, size=16, color=RGBColor(0xE0, 0xF2, 0xFE))

def footer(slide, page_num):
    add_rect(slide, 0, prs.slide_height - Inches(0.4), prs.slide_width, Inches(0.4), LIGHT)
    add_text(slide, Inches(0.5), prs.slide_height - Inches(0.38), Inches(8), Inches(0.3), "MedTrack AI - Medicine Expiry Tracker", size=10, color=GRAY)
    add_text(slide, prs.slide_width - Inches(1.5), prs.slide_height - Inches(0.38), Inches(1), Inches(0.3), str(page_num), size=10, color=GRAY, align=PP_ALIGN.RIGHT)

# ===== SLIDE 1: TITLE =====
s = add_slide()
add_rect(s, 0, 0, prs.slide_width, prs.slide_height, LIGHT)
add_rect(s, 0, 0, prs.slide_width, Inches(2.5), BLUE)
add_rect(s, 0, Inches(2.5), prs.slide_width, Inches(0.1), GREEN)
add_text(s, Inches(0.8), Inches(0.5), Inches(11.5), Inches(0.8), "AI-Based Medicine Expiry Tracker", size=44, color=WHITE, bold=True)
add_text(s, Inches(0.8), Inches(1.4), Inches(11.5), Inches(0.6), "Using OCR and Image Processing", size=28, color=RGBColor(0xE0, 0xF2, 0xFE))
add_text(s, Inches(0.8), Inches(3.0), Inches(11.5), Inches(0.5), "MedTrack AI", size=24, color=BLUE, bold=True)
add_text(s, Inches(0.8), Inches(3.6), Inches(11.5), Inches(0.5), "A Full-Stack Flask Web Application", size=18, color=GRAY)
add_text(s, Inches(0.8), Inches(4.4), Inches(11.5), Inches(0.4), "Technologies: Python, Flask, OpenCV, EasyOCR, SQLite, Bootstrap 5", size=14, color=GRAY)
add_text(s, Inches(0.8), Inches(6.2), Inches(11.5), Inches(0.4), "Presented by: Kilo (AI Software Engineer)", size=14, color=GRAY)

# ===== SLIDE 2: PROJECT OBJECTIVE =====
s = add_slide()
header(s, "Project Objective", "Purpose and goals of the application")
add_text(s, Inches(0.5), Inches(1.5), Inches(6), Inches(5.5),
    "Develop a complete, functional, user-friendly web application called \u201cMedTrack AI\u201d "
    "that helps users track medicine expiry dates by scanning medicine packaging using a camera "
    "or uploading an image.", size=18, color=DARK)
add_bullet(s, Inches(0.5), Inches(3.0), Inches(6), Inches(4), [
    "Automatically identify medicine details and expiry dates using OCR & image processing",
    "Prevent consumption of expired medicines through timely alerts",
    "Maintain individual medicine records per user with secure authentication",
    "Provide dashboard analytics and exportable CSV reports",
], size=16)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=BLUE)
add_text(s, Inches(7.2), Inches(1.8), Inches(5.2), Inches(0.5), "Key Problems Solved", size=20, color=BLUE, bold=True)
add_bullet(s, Inches(7.2), Inches(2.5), Inches(5.2), Inches(4.2), [
    "Expired medicines being accidentally consumed",
    "Difficulty reading small expiry print on packaging",
    "No centralized tracking for personal medicine inventory",
    "Lack of automated expiry notifications",
], size=16, color=DARK)
footer(s, 2)

# ===== SLIDE 3: TECHNOLOGIES =====
s = add_slide()
header(s, "Technology Stack", "Tools and frameworks used")
tech = [
    ("Frontend", "HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js, Bootstrap Icons", BLUE),
    ("Backend", "Python, Flask, Werkzeug (password hashing)", GREEN),
    ("AI & Image Processing", "OpenCV, EasyOCR (Tesseract fallback), NumPy, Pillow, Regex", ORANGE),
    ("Database", "SQLite (per-user isolated records)", RED),
    ("Testing", "pytest (5 automated tests)", GREEN),
]
y = 1.7
for i, (cat, desc, col) in enumerate(tech):
    add_rect(s, Inches(0.5), Inches(y), Inches(12.3), Inches(0.85), LIGHT, line=col)
    add_text(s, Inches(0.8), Inches(y + 0.1), Inches(2.2), Inches(0.6), cat, size=18, color=col, bold=True)
    add_text(s, Inches(3.2), Inches(y + 0.1), Inches(9.4), Inches(0.6), desc, size=15, color=DARK)
    y += 1.0
footer(s, 3)

# ===== SLIDE 4: MAIN FEATURES =====
s = add_slide()
header(s, "Main Features", "Eight core modules implemented")
features = [
    ("A. User Authentication", "Registration, login, secure password hashing, per-user data isolation", GREEN),
    ("B. Medicine Image Upload", "JPG/JPEG/PNG support, drag-drop, camera capture, image preview", BLUE),
    ("C. OCR-Based Detection", "OpenCV preprocessing + EasyOCR extracts name, MFG, EXP, batch", ORANGE),
    ("D. Expiry Detection", "Regex for MM/YYYY, MM/YY, DD/MM/YYYY, DD-MM-YYYY + validation", RED),
    ("E. Medicine Dashboard", "KPI cards, Chart.js charts, live stats from SQLite", GREEN),
    ("F. Expiry Alerts", "Expired (Red), Expiring Soon (Orange), Safe (Green) color-coded", ORANGE),
    ("G. Medicine Management", "Add, edit, delete, search, filter, view images", BLUE),
    ("H. Reports", "Filtered lists + CSV download", RED),
]
y = 1.5
for i, (title, desc, col) in enumerate(features):
    col_pos = i % 2
    row_pos = i // 2
    l = Inches(0.5 + col_pos * 6.3)
    t = Inches(1.5 + row_pos * 1.35)
    add_rect(s, l, t, Inches(6.0), Inches(1.2), LIGHT, line=col)
    add_text(s, l + Inches(0.2), t + Inches(0.08), Inches(5.6), Inches(0.3), title, size=16, color=col, bold=True)
    add_text(s, l + Inches(0.2), t + Inches(0.4), Inches(5.6), Inches(0.75), desc, size=12, color=DARK)
footer(s, 4)

# ===== SLIDE 5: APPLICATION WORKFLOW =====
s = add_slide()
header(s, "Application Workflow", "Step-by-step user journey")
steps = [
    "User opens application",
    "Register or Login",
    "Upload or capture medicine image",
    "OpenCV preprocesses image",
    "EasyOCR extracts text",
    "Python identifies name, MFG, EXP, batch",
    "Display extracted info for verification",
    "User corrects & saves to SQLite",
    "Dashboard calculates expiry status",
    "Alerts shown for expired/soon-to-expire",
]
y = 1.6
for i, step in enumerate(steps):
    col_pos = i % 2
    row_pos = i // 2
    l = Inches(0.5 + col_pos * 6.0)
    t = Inches(1.5 + row_pos * 0.62)
    add_rect(s, l, t, Inches(5.7), Inches(0.55), LIGHT, line=BLUE)
    add_text(s, l + Inches(0.2), t + Inches(0.05), Inches(5.3), Inches(0.45), f"{i+1}. {step}", size=14, color=DARK)
footer(s, 5)

# ===== SLIDE 6: DATABASE DESIGN =====
s = add_slide()
header(s, "Database Design", "SQLite schema")
add_rect(s, Inches(0.5), Inches(1.5), Inches(6), Inches(2.2), LIGHT, line=BLUE)
add_text(s, Inches(0.8), Inches(1.7), Inches(5.4), Inches(0.4), "Users Table", size=18, color=BLUE, bold=True)
add_bullet(s, Inches(0.8), Inches(2.1), Inches(5.4), Inches(1.5), [
    "user_id, username, email, password_hash, alert_days, created_at",
    "Passwords hashed with Werkzeug (PBKDF2/scrypt)",
], size=13)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(2.2), LIGHT, line=GREEN)
add_text(s, Inches(7.1), Inches(1.7), Inches(5.4), Inches(0.4), "Medicines Table", size=18, color=GREEN, bold=True)
add_bullet(s, Inches(7.1), Inches(2.1), Inches(5.4), Inches(1.5), [
    "medicine_id, user_id, medicine_name, manufacturing_date, expiry_date",
    "batch_number, image_path, notes, created_at",
    "Foreign key: user_id → Users (ON DELETE CASCADE)",
], size=13)
add_rect(s, Inches(0.5), Inches(3.9), Inches(12.3), Inches(2.6), LIGHT, line=ORANGE)
add_text(s, Inches(0.8), Inches(4.1), Inches(11.5), Inches(0.4), "Sample Data Seeded", size=18, color=ORANGE, bold=True)
add_bullet(s, Inches(0.8), Inches(4.6), Inches(11.6), Inches(1.8), [
    "Demo account: demo@medtrack.ai / Demo@123",
    "6 sample medicines: Paracetamol, Amoxicillin, Cetirizine, Azithromycin, Vitamin D3, Ibuprofen",
    "Covers Expired, Expiring Soon, and Safe statuses relative to today",
], size=14)
footer(s, 6)

# ===== SLIDE 7: PROJECT STRUCTURE =====
s = add_slide()
header(s, "Project Structure", "Organized file layout")
add_text(s, Inches(0.5), Inches(1.5), Inches(12), Inches(5.5),
"""medicine_expiry_tracker/
  app.py                  Flask routes, auth, API, CSV export
  database.py             SQLite schema, CRUD, dashboard stats, seeder
  ocr_engine.py           OpenCV preprocessing + EasyOCR/Tesseract
  expiry_detector.py      Regex date parser, validator, status evaluator
  generate_samples.py     Sample medicine strip image generator
  requirements.txt        Python dependencies
  README.md               Setup & execution instructions
  uploads/                Per-user uploaded & preprocessed images
  instance/               SQLite database
  templates/              base, login, register, dashboard, scan, inventory,
                            alerts, reports, settings (9 HTML pages)
  static/                 css/style.css, js/app.js, js/scan.js, images/samples/
  tests/                  test_app.py (5 passing pytest tests)""", size=14, color=DARK, font="Consolas")
footer(s, 7)

# ===== SLIDE 8: OCR & EXPIRY DETECTION =====
s = add_slide()
header(s, "OCR & Expiry Detection Pipeline", "OpenCV preprocessing + EasyOCR + Regex")
add_bullet(s, Inches(0.5), Inches(1.5), Inches(6), Inches(5), [
    "Image loading with Unicode-safe path handling",
    "Upscaling small images for fine print legibility",
    "Grayscale conversion, Non-Local Means denoising",
    "CLAHE contrast enhancement + sharpening",
    "Adaptive Gaussian & Otsu thresholding",
    "EasyOCR text extraction with line grouping",
    "Date candidates made clickable for user verification",
], size=14)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=RED)
add_text(s, Inches(7.1), Inches(1.8), Inches(5.4), Inches(0.4), "Supported Date Formats", size=18, color=RED, bold=True)
add_bullet(s, Inches(7.1), Inches(2.3), Inches(5.4), Inches(4.2), [
    "MM/YYYY, MM/YY, DD/MM/YYYY, DD-MM-YYYY",
    "YYYY-MM-DD, YYYY/MM/DD",
    "Month-name formats (AUG 2027, DEC-26)",
    "OCR digit-letter confusion correction (O→0, S→5)",
    "Calendar validation (e.g., 31/02 rejected)",
], size=14)
footer(s, 8)

# ===== SLIDE 9: DASHBOARD & ALERTS =====
s = add_slide()
header(s, "Dashboard & Expiry Alerts", "Real-time status from SQLite database")
add_rect(s, Inches(0.5), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=BLUE)
add_text(s, Inches(0.8), Inches(1.7), Inches(5.4), Inches(0.4), "Dashboard KPIs", size=18, color=BLUE, bold=True)
add_bullet(s, Inches(0.8), Inches(2.2), Inches(5.4), Inches(4.5), [
    "Total Medicines tracked",
    "Expired (Red) - do not consume",
    "Expiring Soon (Orange) - within 30 days",
    "Safe to Use (Green)",
    "Chart.js doughnut + bar charts",
    "Priority expiries table",
], size=14)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=ORANGE)
add_text(s, Inches(7.1), Inches(1.7), Inches(5.4), Inches(0.4), "Alert Categories", size=18, color=ORANGE, bold=True)
add_bullet(s, Inches(7.1), Inches(2.2), Inches(5.4), Inches(4.5), [
    "Expired: date passed (Red badge)",
    "Expiring Soon: ≤30 days (Orange badge)",
    "Safe: >30 days (Green badge)",
    "Color-coded pills in tables",
    "Banner warnings on dashboard",
], size=14)
footer(s, 9)

# ===== SLIDE 10: TESTING RESULTS =====
s = add_slide()
header(s, "Testing Results", "All 5 automated tests passed")
add_rect(s, Inches(0.5), Inches(1.5), Inches(6), Inches(2.2), LIGHT, line=GREEN)
add_text(s, Inches(0.8), Inches(1.7), Inches(5.4), Inches(0.4), "pytest: 5 passed", size=20, color=GREEN, bold=True)
add_bullet(s, Inches(0.8), Inches(2.2), Inches(5.4), Inches(1.4), [
    "Date format parsing & validation",
    "Dynamic expiry status categories",
    "Auth registration, login, isolation",
    "CRUD, search, filter, CSV report",
    "Real OCR pipeline on sample images",
], size=13)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=BLUE)
add_text(s, Inches(7.1), Inches(1.8), Inches(5.4), Inches(0.4), "Verified Endpoints", size=18, color=BLUE, bold=True)
add_bullet(s, Inches(7.1), Inches(2.3), Inches(5.4), Inches(4.2), [
    "Login, Register, Dashboard, Scan, Inventory",
    "Alerts, Reports, Settings - all HTTP 200",
    "OCR: Paracetamol → 2028-08-31, confidence 76.5%",
    "Save scanned medicine with flash confirmation",
    "Demo account pre-seeded with samples",
], size=14)
footer(s, 10)

# ===== SLIDE 11: HOW TO RUN =====
s = add_slide()
header(s, "Installation & Setup", "Run locally in VS Code or terminal")
steps = [
    ("1", "Open project folder", 'cd "medicine_expiry_tracker"'),
    ("2", "Create virtual env", "python -m venv .venv\n.venv\\Scripts\\Activate.ps1"),
    ("3", "Install dependencies", "pip install -r requirements.txt"),
    ("4", "Run the app", "python app.py"),
    ("5", "Open browser", "http://127.0.0.1:5000"),
]
y = 1.6
for num, title, cmd in steps:
    add_rect(s, Inches(0.5), Inches(y), Inches(1.2), Inches(0.9), BLUE)
    add_text(s, Inches(0.5), Inches(y + 0.15), Inches(1.2), Inches(0.6), num, size=24, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_text(s, Inches(1.9), Inches(y + 0.05), Inches(3), Inches(0.4), title, size=16, color=DARK, bold=True)
    add_text(s, Inches(5.1), Inches(y + 0.05), Inches(7.6), Inches(0.8), cmd, size=13, color=BLUE, font="Consolas")
    y += 1.05
add_text(s, Inches(0.5), Inches(7.0), Inches(12), Inches(0.4), "Demo: demo@medtrack.ai / Demo@123  |  First OCR run downloads EasyOCR weights (~100MB)", size=12, color=GRAY)
footer(s, 11)

# ===== SLIDE 12: CONCLUSION =====
s = add_slide()
header(s, "Conclusion", "Deliverables & future scope")
add_rect(s, Inches(0.5), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=GREEN)
add_text(s, Inches(0.8), Inches(1.7), Inches(5.4), Inches(0.4), "Deliverables", size=18, color=GREEN, bold=True)
add_bullet(s, Inches(0.8), Inches(2.2), Inches(5.4), Inches(4.5), [
    "Fully functional Flask web application",
    "OpenCV + EasyOCR integration working",
    "SQLite database with per-user isolation",
    "Dynamic expiry status & color-coded alerts",
    "Dashboard with Chart.js analytics",
    "CSV report export",
    "9 responsive HTML pages",
    "Sample data for testing",
    "5 passing automated tests",
], size=13)
add_rect(s, Inches(6.8), Inches(1.5), Inches(6), Inches(5.4), LIGHT, line=BLUE)
add_text(s, Inches(7.1), Inches(1.8), Inches(5.4), Inches(0.4), "Future Enhancements", size=18, color=BLUE, bold=True)
add_bullet(s, Inches(7.1), Inches(2.3), Inches(5.4), Inches(4.2), [
    "Email/SMS expiry notifications",
    "Barcode/QR code scanning",
    "Multi-language support",
    "Cloud deployment (Heroku/AWS)",
    "Medicine reminder scheduler",
], size=14)
footer(s, 12)

prs.save("MedTrack_AI_Medicine_Expiry_Tracker.pptx")
print("PPTX created: MedTrack_AI_Medicine_Expiry_Tracker.pptx")
print("Slides:", len(prs.slides.__iter__.__self__._sldIdLst))