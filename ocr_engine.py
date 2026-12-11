"""
OpenCV Image Preprocessing & OCR Engine for Medicine Packaging.

Pipeline:
1. Safe image loading (supports Windows paths with spaces/Unicode)
2. Upscaling small packaging photos for legible print recognition
3. Grayscale conversion
4. Noise removal (Non-Local Means / Bilateral filtering)
5. Contrast enhancement (CLAHE)
6. Thresholding (Adaptive Gaussian & Otsu)
7. OCR extraction (EasyOCR primary, optional Tesseract fallback)
8. Spatial row grouping so labels like "EXP" and dates like "08/2027" align on the same line
9. Structured extraction of Medicine Name, MFG Date, EXP Date, and Batch Number
"""

from __future__ import annotations

import os
import re
import shutil
import threading
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from expiry_detector import extract_dates_from_text

_READER_LOCK = threading.Lock()
_EASYOCR_READER = None


def _get_easyocr_reader():
    """Lazily initialize and cache the EasyOCR reader."""
    global _EASYOCR_READER
    with _READER_LOCK:
        if _EASYOCR_READER is None:
            import easyocr  # noqa: PLC0415

            _EASYOCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
        return _EASYOCR_READER


def load_image_bgr(image_path: str) -> np.ndarray:
    """Safely load an image from disk as BGR numpy array."""
    if not os.path.isfile(image_path):
        raise FileNotFoundError(f"Image file not found: {image_path}")
    data = np.fromfile(image_path, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None or image.size == 0:
        raise ValueError("Unable to decode the uploaded image. Please upload a valid JPG or PNG file.")
    return image


def preprocess_image(
    image_path: str, save_preview_path: Optional[str] = None
) -> Dict[str, np.ndarray]:
    """
    Apply OpenCV preprocessing to improve OCR accuracy on medicine strips & cartons:
    - Resize/upscale if too small
    - Grayscale conversion
    - Noise removal
    - Contrast enhancement (CLAHE)
    - Adaptive & Otsu thresholding
    """
    bgr = load_image_bgr(image_path)
    height, width = bgr.shape[:2]

    # Upscale small images so fine print on strips becomes readable
    if width < 1000:
        scale = 1200.0 / max(width, 1)
        scale = min(scale, 3.0)
        bgr = cv2.resize(
            bgr,
            (int(width * scale), int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
    elif width > 2400:
        scale = 2000.0 / width
        bgr = cv2.resize(
            bgr,
            (int(width * scale), int(height * scale)),
            interpolation=cv2.INTER_AREA,
        )

    # 1. Grayscale conversion
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    # 2. Noise removal (edge-preserving denoising)
    denoised = cv2.fastNlMeansDenoising(gray, None, h=10, templateWindowSize=7, searchWindowSize=21)

    # 3. Image enhancement via CLAHE (Contrast Limited Adaptive Histogram Equalization)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # Light sharpening to crisp up dot-matrix / foil-embossed text
    sharpen_kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
    sharpened = cv2.filter2D(enhanced, -1, sharpen_kernel)

    # 4. Thresholding (Adaptive Gaussian & Otsu)
    adaptive_thresh = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        10,
    )
    _, otsu_thresh = cv2.threshold(
        enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    if save_preview_path:
        os.makedirs(os.path.dirname(save_preview_path), exist_ok=True)
        ext = os.path.splitext(save_preview_path)[1] or ".png"
        ok, buf = cv2.imencode(ext, enhanced)
        if ok:
            buf.tofile(save_preview_path)

    return {
        "bgr": bgr,
        "gray": gray,
        "enhanced": enhanced,
        "sharpened": sharpened,
        "adaptive": adaptive_thresh,
        "otsu": otsu_thresh,
    }


def _group_easyocr_into_lines(detections: List[Any]) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Group EasyOCR bounding-box detections into horizontal reading lines
    so labels like 'EXP.' and dates like '08/2027' on the same row stay together.
    """
    items: List[Dict[str, Any]] = []
    for det in detections:
        bbox, text, conf = det
        clean = str(text).strip()
        if not clean:
            continue
        xs = [pt[0] for pt in bbox]
        ys = [pt[1] for pt in bbox]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        y_center = (y_min + y_max) / 2.0
        height = max(1.0, y_max - y_min)
        items.append(
            {
                "text": clean,
                "conf": float(conf),
                "x_min": x_min,
                "x_max": x_max,
                "y_center": y_center,
                "height": height,
            }
        )

    if not items:
        return [], []

    items.sort(key=lambda it: (it["y_center"], it["x_min"]))

    rows: List[List[Dict[str, Any]]] = []
    for item in items:
        placed = False
        for row in rows:
            avg_y = sum(r["y_center"] for r in row) / len(row)
            avg_h = sum(r["height"] for r in row) / len(row)
            if abs(item["y_center"] - avg_y) <= max(14.0, avg_h * 0.6):
                row.append(item)
                placed = True
                break
        if not placed:
            rows.append([item])

    lines: List[str] = []
    for row in rows:
        row.sort(key=lambda it: it["x_min"])
        line_text = " ".join(it["text"] for it in row)
        lines.append(line_text)

    return lines, items


def _run_easyocr(image_array: np.ndarray) -> Tuple[List[str], List[Dict[str, Any]]]:
    reader = _get_easyocr_reader()
    detections = reader.readtext(image_array, detail=1, paragraph=False)
    return _group_easyocr_into_lines(detections)


def _run_tesseract_if_available(image_array: np.ndarray) -> List[str]:
    """Optional Tesseract fallback if binary is installed on the host machine."""
    if shutil.which("tesseract") is None:
        return []
    try:
        import pytesseract  # noqa: PLC0415

        raw = pytesseract.image_to_string(image_array, config="--psm 6")
        return [ln.strip() for ln in raw.splitlines() if ln.strip()]
    except Exception:
        return []


BATCH_PATTERNS = [
    re.compile(
        r"\b(?:B\.?\s*NO\.?|BATCH\s*(?:NO\.?|NUMBER|#)?|LOT\s*(?:NO\.?|#)?|B\.?\s*N\.?|BN)\s*[:.\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,18})\b",
        re.IGNORECASE,
    ),
]

NON_NAME_PATTERNS = re.compile(
    r"\b(?:MFG|MFD|EXP|EXPIRY|BATCH|B\.?\s*NO|LOT|MRP|PRICE|RS\.?|INR|LIC\.?|REG\.?|STORE|KEEP|COOL|DRY|PROTECT|CHILDREN|DOSAGE|COMPOSITION|EACH|CONTAINS|SCHEDULE|WARNING|CAUTION|MANUFACTURED|MARKETED|DIST\.?|PVT|LTD|INDIA|CAPSULES?\s+CONTAIN)\b",
    re.IGNORECASE,
)

MED_FORM_KEYWORDS = re.compile(
    r"\b(?:TAB(?:LET)?S?|CAP(?:SULE)?S?|SYRUP|SUSPENSION|GEL|CREAM|OINTMENT|DROPS|INJECTION|SOLUTION|POWDER|SPRAY|INHALER|STRIP|MG|MCG|ML|IU|IP|BP|USP)\b",
    re.IGNORECASE,
)


def extract_batch_number(text: str) -> str:
    """Extract batch or lot number from OCR text."""
    if not text:
        return ""
    for pattern in BATCH_PATTERNS:
        m = pattern.search(text)
        if m:
            candidate = m.group(1).strip(" .:-").upper()
            # Fix common OCR 'O' -> '0' confusion when flanked by digits (e.g., 24O9 -> 2409)
            candidate = re.sub(r"(?<=\d)O(?=\d)", "0", candidate)
            # Avoid accidentally capturing keywords like DATE or NO
            if candidate not in {"DATE", "NO", "NUMBER", "EXP", "MFG"} and any(
                ch.isdigit() for ch in candidate
            ):
                return candidate
    return ""


def extract_medicine_name(lines: List[str], ocr_items: List[Dict[str, Any]]) -> str:
    """
    Heuristically identify the medicine name from OCR lines and bounding-box heights.
    """
    if not lines:
        return ""

    # Estimate max text height to prioritize prominent brand/generic headings
    max_height = max((it["height"] for it in ocr_items), default=20.0)
    scored: List[Tuple[float, str]] = []

    for idx, line in enumerate(lines):
        clean = re.sub(r"\s+", " ", line).strip(" |:-_")
        if len(clean) < 3:
            continue
        # Skip lines that are mostly digits/punctuation or date/batch/storage boilerplate
        alpha_count = sum(1 for ch in clean if ch.isalpha())
        if alpha_count < 3:
            continue
        if NON_NAME_PATTERNS.search(clean) and not MED_FORM_KEYWORDS.search(clean):
            continue
        # Skip lines that are mostly a date
        if re.fullmatch(r"[\d/\-.\s]+", clean):
            continue

        score = 0.0
        # Earlier lines on packaging are more likely to be the brand/medicine name
        score += max(0.0, 5.0 - idx * 0.6)
        # Pharmaceutical form or dosage boost (e.g., "Paracetamol 500mg Tablets")
        if MED_FORM_KEYWORDS.search(clean):
            score += 6.0
        # Penalize very long sentences (usage instructions)
        if len(clean.split()) > 7:
            score -= 4.0
        # Match height of items belonging to this line
        matching_heights = [
            it["height"] for it in ocr_items if it["text"].lower() in clean.lower()
        ]
        if matching_heights and max_height > 0:
            score += (max(matching_heights) / max_height) * 5.0

        # Penalize if line has explicit MFG/EXP prefix
        if re.search(r"\b(?:MFG|MFD|EXP|B\.?NO|MRP)\b", clean, re.IGNORECASE):
            score -= 8.0

        scored.append((score, clean))

    if not scored:
        return ""

    scored.sort(key=lambda pair: pair[0], reverse=True)
    best_score, best_line = scored[0]
    if best_score < 0:
        return ""
    return best_line[:120]


def process_medicine_image(
    image_path: str, preview_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Full OpenCV + OCR + Regex pipeline on an uploaded or captured medicine image.

    Returns structured extraction results plus raw OCR text, confidence, and warnings.
    """
    processed = preprocess_image(image_path, save_preview_path=preview_path)

    # Pass 1: Enhanced grayscale (denoised + CLAHE)
    enhanced_lines, enhanced_items = _run_easyocr(processed["enhanced"])
    combined_lines = list(enhanced_lines)
    all_items = list(enhanced_items)

    # Pass 2: Color/BGR resized image (catches colored blister printing that grayscale may flatten)
    bgr_lines, bgr_items = _run_easyocr(processed["bgr"])
    for ln in bgr_lines:
        if ln not in combined_lines:
            combined_lines.append(ln)
    all_items.extend(bgr_items)

    combined_text = "\n".join(combined_lines)
    date_result = extract_dates_from_text(combined_text)

    # Pass 3: If expiry date wasn't found or text was weak, try Otsu & Adaptive thresholded variants
    if not date_result["expiry_date"] or len(combined_text.strip()) < 15:
        for key in ("otsu", "adaptive"):
            extra_lines, extra_items = _run_easyocr(processed[key])
            for ln in extra_lines:
                if ln not in combined_lines:
                    combined_lines.append(ln)
            all_items.extend(extra_items)
        combined_text = "\n".join(combined_lines)
        date_result = extract_dates_from_text(combined_text)

    # Pass 4: Try 90 / 270 degree rotation if still no dates detected (sideways camera photo)
    if not date_result["expiry_date"] and not date_result["manufacturing_date"]:
        for rot_code in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE):
            rotated = cv2.rotate(processed["enhanced"], rot_code)
            rot_lines, rot_items = _run_easyocr(rotated)
            if rot_lines:
                rot_text = "\n".join(rot_lines)
                rot_dates = extract_dates_from_text(rot_text)
                if rot_dates["expiry_date"] or len(rot_text) > len(combined_text):
                    combined_lines = rot_lines + combined_lines
                    all_items = rot_items + all_items
                    combined_text = "\n".join(combined_lines)
                    date_result = rot_dates
                    if rot_dates["expiry_date"]:
                        break

    # Optional Tesseract supplement if installed
    if not date_result["expiry_date"]:
        tess_lines = _run_tesseract_if_available(processed["enhanced"])
        if tess_lines:
            for ln in tess_lines:
                if ln not in combined_lines:
                    combined_lines.append(ln)
            combined_text = "\n".join(combined_lines)
            date_result = extract_dates_from_text(combined_text)

    medicine_name = extract_medicine_name(enhanced_lines or combined_lines, all_items)
    batch_number = extract_batch_number(combined_text)

    avg_conf = (
        sum(it["conf"] for it in all_items) / len(all_items) if all_items else 0.0
    )

    warnings = list(date_result.get("warnings", []))
    if not medicine_name:
        warnings.append("Medicine name could not be reliably identified. Please enter or verify it.")

    needs_verification = bool(
        date_result.get("needs_verification", True)
        or not medicine_name
        or avg_conf < 0.45
    )

    return {
        "medicine_name": medicine_name,
        "manufacturing_date": date_result.get("manufacturing_date", ""),
        "expiry_date": date_result.get("expiry_date", ""),
        "manufacturing_raw": date_result.get("manufacturing_raw", ""),
        "expiry_raw": date_result.get("expiry_raw", ""),
        "batch_number": batch_number,
        "raw_text": combined_text,
        "ocr_confidence": round(avg_conf * 100, 1),
        "date_confidence": date_result.get("confidence", "low"),
        "date_candidates": date_result.get("all_candidates", []),
        "needs_verification": needs_verification,
        "warnings": warnings,
    }
