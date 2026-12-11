"""
Expiry Date Detection, Validation, Normalization, and Status Evaluation Module.

Supports common pharmaceutical date formats:
- MM/YYYY, MM-YYYY, MM.YYYY
- MM/YY, MM-YY, MM.YY
- DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY
- DD/MM/YY, DD-MM-YY, DD.MM.YY
- YYYY-MM-DD, YYYY/MM/DD
- Month-name formats (e.g., AUG 2027, 15 AUG 2027, DEC-26)
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple


MONTH_MAP = {
    "JAN": 1, "JANUARY": 1,
    "FEB": 2, "FEBRUARY": 2,
    "MAR": 3, "MARCH": 3,
    "APR": 4, "APRIL": 4,
    "MAY": 5,
    "JUN": 6, "JUNE": 6,
    "JUL": 7, "JULY": 7,
    "AUG": 8, "AUGUST": 8,
    "SEP": 9, "SEPT": 9, "SEPTEMBER": 9,
    "OCT": 10, "OCTOBER": 10,
    "NOV": 11, "NOVEMBER": 11,
    "DEC": 12, "DECEMBER": 12,
}

EXPIRY_KEYWORDS = re.compile(
    r"\b(?:EXPIRY\s*DATE|EXP\.?\s*DATE|EXPIRES?\s*ON|EXPIRES?|EXP\.?|USE\s*BEFORE|BEST\s*BEFORE|USE\s*BY|VALID\s*UPTO|VALID\s*TILL|E\s*:)\b",
    re.IGNORECASE,
)

MFG_KEYWORDS = re.compile(
    r"\b(?:MFG\.?\s*DATE|MFD\.?\s*DATE|MANUFACTURED\s*(?:ON|DATE)?|MANUF\.?|MFG\.?|MFD\.?|M\.?\s*D\.?|M\s*:)\b",
    re.IGNORECASE,
)

# Regexes ordered from most specific to least specific.
# Negative lookbehind/lookahead prevents partial sub-date matches like "02/2027" inside an invalid "31/02/2027".
DATE_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    # YYYY-MM-DD or YYYY/MM/DD
    ("YMD", re.compile(r"(?<![\d/\-.])((?:19|20)\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})(?![\d/\-.])")),
    # DD/MM/YYYY or DD-MM-YYYY or DD.MM.YYYY
    ("DMY4", re.compile(r"(?<![\d/\-.])(\d{1,2})[/\-.](\d{1,2})[/\-.]((?:19|20)\d{2})(?![\d/\-.])")),
    # DD MMM YYYY or DD-MMM-YYYY (e.g., 15 AUG 2027)
    ("DMonY", re.compile(r"(?<![\d/\-.])(\d{1,2})[\s/\-.]+([A-Za-z]{3,9})[\s/\-.]+((?:19|20)?\d{2})(?![\d/\-.])")),
    # MMM YYYY or MMM-YY (e.g., AUG 2027, DEC-26)
    ("MonY", re.compile(r"\b([A-Za-z]{3,9})[\s/\-.]+((?:19|20)?\d{2})(?![\d/\-.])")),
    # MM/YYYY or MM-YYYY or MM.YYYY
    ("MY4", re.compile(r"(?<![\d/\-.])(\d{1,2})[/\-.]((?:19|20)\d{2})(?![\d/\-.])")),
    # DD/MM/YY or DD-MM-YY
    ("DMY2", re.compile(r"(?<![\d/\-.])(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2})(?![\d/\-.])")),
    # MM/YY or MM-YY or MM.YY
    ("MY2", re.compile(r"(?<![\d/\-.])(\d{1,2})[/\-.](\d{2})(?![\d/\-.])")),
]


def _normalize_ocr_date_chars(segment: str) -> str:
    """Fix common OCR digit-letter confusions inside likely date substrings."""
    cleaned = segment.strip()
    # Replace OCR confusions only when adjacent to digits or date separators
    replacements = [
        (r"(?<=[\d/\-.])O|O(?=[\d/\-.])", "0"),
        (r"(?<=[\d/\-.])o|o(?=[\d/\-.])", "0"),
        (r"(?<=[\d/\-.])[Il|]|[Il|](?=[\d/\-.])", "1"),
        (r"(?<=[\d/\-.])S|S(?=[\d/\-.])", "5"),
        (r"(?<=[\d/\-.])B|B(?=[\d/\-.])", "8"),
    ]
    for pattern, repl in replacements:
        cleaned = re.sub(pattern, repl, cleaned)
    return cleaned


def _expand_year(year_str: str) -> Optional[int]:
    """Convert 2-digit or 4-digit year string to a valid 4-digit year."""
    if not year_str.isdigit():
        return None
    val = int(year_str)
    if len(year_str) == 2:
        val = 2000 + val if val <= 79 else 1900 + val
    if 1990 <= val <= 2055:
        return val
    return None


def _build_date(year: int, month: int, day: Optional[int] = None) -> Optional[date]:
    """Validate and build a date object. If day is omitted, use last day of month."""
    if not (1990 <= year <= 2055) or not (1 <= month <= 12):
        return None
    last_day = calendar.monthrange(year, month)[1]
    resolved_day = last_day if day is None else day
    if not (1 <= resolved_day <= last_day):
        return None
    try:
        return date(year, month, resolved_day)
    except ValueError:
        return None


def parse_date_string(raw_str: str) -> Optional[date]:
    """
    Parse a single user-supplied or OCR-extracted date string into a Python date.
    Supports YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, MM/YYYY, MM/YY, and Month-Year.
    """
    if not raw_str or not isinstance(raw_str, str):
        return None

    text = _normalize_ocr_date_chars(raw_str.strip())

    # Try exact ISO format first
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            dt = datetime.strptime(text, fmt).date()
            if 1990 <= dt.year <= 2055:
                return dt
        except ValueError:
            pass

    for kind, pattern in DATE_PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        parsed = _groups_to_date(kind, m.groups())
        if parsed is not None:
            return parsed

    return None


def _groups_to_date(kind: str, groups: Tuple[str, ...]) -> Optional[date]:
    """Convert regex match groups into a validated date object."""
    try:
        if kind == "YMD":
            year = _expand_year(groups[0])
            month = int(groups[1])
            day = int(groups[2])
            return _build_date(year, month, day) if year else None

        if kind in ("DMY4", "DMY2"):
            day = int(groups[0])
            month = int(groups[1])
            year = _expand_year(groups[2])
            # Handle US-style MM/DD/YYYY gracefully if day > 12 isn't the issue
            if month > 12 and 1 <= day <= 12:
                day, month = month, day
            return _build_date(year, month, day) if year else None

        if kind in ("MY4", "MY2"):
            month = int(groups[0])
            year = _expand_year(groups[1])
            return _build_date(year, month, None) if year else None

        if kind == "DMonY":
            day = int(groups[0])
            month = MONTH_MAP.get(groups[1].upper())
            year = _expand_year(groups[2])
            if month and year:
                return _build_date(year, month, day)
            return None

        if kind == "MonY":
            month = MONTH_MAP.get(groups[0].upper())
            year = _expand_year(groups[1])
            if month and year:
                return _build_date(year, month, None)
            return None
    except (ValueError, TypeError):
        return None
    return None


def _find_dates_in_line(line: str) -> List[Dict[str, Any]]:
    """Find all non-overlapping valid dates in a line of text."""
    normalized = _normalize_ocr_date_chars(line)
    occupied_spans: List[Tuple[int, int]] = []
    found: List[Dict[str, Any]] = []

    def _overlaps(start: int, end: int) -> bool:
        return any(not (end <= s or start >= e) for s, e in occupied_spans)

    for kind, pattern in DATE_PATTERNS:
        for match in pattern.finditer(normalized):
            start, end = match.span()
            if _overlaps(start, end):
                continue
            parsed = _groups_to_date(kind, match.groups())
            if parsed is not None:
                occupied_spans.append((start, end))
                found.append({
                    "raw": match.group(0),
                    "date": parsed,
                    "iso": parsed.isoformat(),
                    "start": start,
                    "end": end,
                    "kind": kind,
                })

    found.sort(key=lambda item: item["start"])
    return found


def extract_dates_from_text(ocr_text: str) -> Dict[str, Any]:
    """
    Extract manufacturing_date and expiry_date from OCR text using regexes
    and keyword proximity analysis.

    Returns a dictionary:
    {
        "manufacturing_date": "YYYY-MM-DD" or "",
        "expiry_date": "YYYY-MM-DD" or "",
        "manufacturing_raw": str,
        "expiry_raw": str,
        "all_candidates": [...],
        "confidence": "high" | "medium" | "low",
        "needs_verification": bool,
        "warnings": [str, ...],
    }
    """
    if not ocr_text or not ocr_text.strip():
        return {
            "manufacturing_date": "",
            "expiry_date": "",
            "manufacturing_raw": "",
            "expiry_raw": "",
            "all_candidates": [],
            "confidence": "low",
            "needs_verification": True,
            "warnings": ["No readable text was detected in the image."],
        }

    lines = [ln.strip() for ln in ocr_text.splitlines() if ln.strip()]
    exp_candidates: List[Dict[str, Any]] = []
    mfg_candidates: List[Dict[str, Any]] = []
    unlabeled_candidates: List[Dict[str, Any]] = []
    all_candidates: List[Dict[str, Any]] = []

    for idx, line in enumerate(lines):
        line_dates = _find_dates_in_line(line)
        # Also inspect combined current + next line when label is on one line and date on the next
        if not line_dates and idx + 1 < len(lines):
            next_dates = _find_dates_in_line(lines[idx + 1])
            if next_dates and EXPIRY_KEYWORDS.search(line) and not EXPIRY_KEYWORDS.search(lines[idx + 1]):
                for d in next_dates:
                    d_copy = dict(d, source_line=f"{line} {lines[idx + 1]}")
                    exp_candidates.append(d_copy)
            elif next_dates and MFG_KEYWORDS.search(line) and not MFG_KEYWORDS.search(lines[idx + 1]):
                for d in next_dates:
                    d_copy = dict(d, source_line=f"{line} {lines[idx + 1]}")
                    mfg_candidates.append(d_copy)

        if not line_dates:
            continue

        exp_matches = list(EXPIRY_KEYWORDS.finditer(line))
        mfg_matches = list(MFG_KEYWORDS.finditer(line))

        for d in line_dates:
            d["source_line"] = line
            all_candidates.append(d)

            # Determine closest preceding or inline keyword
            best_label = None
            best_dist = 10**6

            for m in exp_matches:
                dist = d["start"] - m.end() if d["start"] >= m.end() else (m.start() - d["end"]) + 50
                if dist >= -5 and dist < best_dist:
                    best_dist = dist
                    best_label = "EXP"

            for m in mfg_matches:
                dist = d["start"] - m.end() if d["start"] >= m.end() else (m.start() - d["end"]) + 50
                if dist >= -5 and dist < best_dist:
                    best_dist = dist
                    best_label = "MFG"

            if best_label == "EXP":
                exp_candidates.append(d)
            elif best_label == "MFG":
                mfg_candidates.append(d)
            else:
                unlabeled_candidates.append(d)

    warnings: List[str] = []
    mfg_pick: Optional[Dict[str, Any]] = mfg_candidates[0] if mfg_candidates else None
    exp_pick: Optional[Dict[str, Any]] = exp_candidates[0] if exp_candidates else None
    confidence = "high"
    needs_verification = False

    # Deduplicate unlabeled candidates by ISO date
    unique_unlabeled: List[Dict[str, Any]] = []
    seen_iso = set()
    for c in unlabeled_candidates:
        if c["iso"] not in seen_iso:
            seen_iso.add(c["iso"])
            unique_unlabeled.append(c)

    if exp_pick is None and unique_unlabeled:
        sorted_dates = sorted(unique_unlabeled, key=lambda x: x["date"])
        if mfg_pick is not None:
            later = [d for d in sorted_dates if d["date"] >= mfg_pick["date"]]
            exp_pick = later[-1] if later else sorted_dates[-1]
        elif len(sorted_dates) >= 2:
            mfg_pick = sorted_dates[0]
            exp_pick = sorted_dates[-1]
            warnings.append("Expiry and manufacturing labels were unclear; inferred from chronological order.")
        else:
            exp_pick = sorted_dates[0]
            warnings.append("Expiry label (EXP) was not explicitly detected; please verify the date.")
        confidence = "medium"
        needs_verification = True

    if mfg_pick is None and unique_unlabeled and exp_pick is not None:
        earlier = [d for d in unique_unlabeled if d["date"] < exp_pick["date"]]
        if earlier:
            mfg_pick = sorted(earlier, key=lambda x: x["date"])[0]

    if exp_pick is None:
        confidence = "low"
        needs_verification = True
        warnings.append("Could not confidently detect an expiry date. Please enter or verify it manually.")

    if mfg_pick and exp_pick and mfg_pick["date"] > exp_pick["date"]:
        confidence = "low"
        needs_verification = True
        warnings.append("Detected manufacturing date is later than expiry date. Please verify both dates.")

    return {
        "manufacturing_date": mfg_pick["iso"] if mfg_pick else "",
        "expiry_date": exp_pick["iso"] if exp_pick else "",
        "manufacturing_raw": mfg_pick["raw"] if mfg_pick else "",
        "expiry_raw": exp_pick["raw"] if exp_pick else "",
        "all_candidates": [
            {"raw": c["raw"], "iso": c["iso"], "line": c.get("source_line", "")}
            for c in all_candidates
        ],
        "confidence": confidence,
        "needs_verification": needs_verification,
        "warnings": warnings,
    }


def get_expiry_status(
    expiry_date_str: str,
    reference_date: Optional[date] = None,
    soon_days: int = 30,
) -> Dict[str, Any]:
    """
    Dynamically evaluate medicine expiry status against today's date.

    Categories:
    - Expired (Red / danger): Expiry date has passed (days_remaining < 0)
    - Expiring Soon (Orange / warning): Within next `soon_days` days (0 <= days_remaining <= soon_days)
    - Safe (Green / success): More than `soon_days` days away (days_remaining > soon_days)
    """
    today = reference_date or date.today()
    parsed = parse_date_string(expiry_date_str)

    if parsed is None:
        return {
            "status": "Unknown",
            "badge": "secondary",
            "color": "gray",
            "days_remaining": None,
            "detail": "Invalid expiry date",
        }

    days_remaining = (parsed - today).days

    if days_remaining < 0:
        overdue = abs(days_remaining)
        detail = f"Expired {overdue} day{'s' if overdue != 1 else ''} ago"
        return {
            "status": "Expired",
            "badge": "danger",
            "color": "red",
            "days_remaining": days_remaining,
            "detail": detail,
        }

    if days_remaining <= soon_days:
        detail = "Expires today" if days_remaining == 0 else f"Expires in {days_remaining} day{'s' if days_remaining != 1 else ''}"
        return {
            "status": "Expiring Soon",
            "badge": "warning",
            "color": "orange",
            "days_remaining": days_remaining,
            "detail": detail,
        }

    return {
        "status": "Safe",
        "badge": "success",
        "color": "green",
        "days_remaining": days_remaining,
        "detail": f"Valid for {days_remaining} days",
    }
