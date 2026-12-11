"""
Generate realistic sample medicine packaging images (JPG & PNG) for testing OCR extraction.
"""

from __future__ import annotations

import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLES_DIR = os.path.join(BASE_DIR, "static", "images", "samples")


def _load_font(size: int, bold: bool = False):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def create_strip_image(
    filename: str,
    title: str,
    subtitle: str,
    batch_line: str,
    mfg_line: str,
    exp_line: str,
    bg_color=(242, 246, 250),
    accent_color=(2, 132, 199),
    add_noise: bool = True,
) -> str:
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    width, height = 960, 520
    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Packaging border & top medical accent stripe
    draw.rectangle([20, 20, width - 20, height - 20], outline=(180, 195, 210), width=4)
    draw.rectangle([20, 20, width - 20, 115], fill=accent_color)

    title_font = _load_font(44, bold=True)
    sub_font = _load_font(26, bold=False)
    detail_font = _load_font(34, bold=True)
    small_font = _load_font(22, bold=False)

    draw.text((48, 42), title, fill=(255, 255, 255), font=title_font)
    draw.text((48, 135), subtitle, fill=(51, 65, 85), font=sub_font)

    # Printed batch / MFG / EXP box (simulating back of blister pack)
    draw.rectangle([48, 205, width - 48, 415], fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    draw.text((76, 230), batch_line, fill=(15, 23, 42), font=detail_font)
    draw.text((76, 290), mfg_line, fill=(15, 23, 42), font=detail_font)
    draw.text((76, 350), exp_line, fill=(185, 28, 28), font=detail_font)

    draw.text((48, 445), "Store in a cool, dry place. Keep out of reach of children.", fill=(100, 116, 139), font=small_font)

    if add_noise:
        rng = random.Random(42)
        pixels = img.load()
        for _ in range(2500):
            x = rng.randint(0, width - 1)
            y = rng.randint(0, height - 1)
            r, g, b = pixels[x, y]
            delta = rng.randint(-12, 12)
            pixels[x, y] = (
                max(0, min(255, r + delta)),
                max(0, min(255, g + delta)),
                max(0, min(255, b + delta)),
            )

    out_path = os.path.join(SAMPLES_DIR, filename)
    img.save(out_path)
    return out_path


def create_unclear_image(filename: str = "unclear_strip.png") -> str:
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    img = Image.new("RGB", (640, 360), color=(215, 220, 225))
    draw = ImageDraw.Draw(img)
    font = _load_font(26, bold=False)
    draw.text((60, 140), "Sample Strip (Damaged Label)", fill=(160, 165, 170), font=font)
    img = img.filter(ImageFilter.GaussianBlur(radius=3.5))
    out_path = os.path.join(SAMPLES_DIR, filename)
    img.save(out_path)
    return out_path


def generate_all_samples() -> list[str]:
    paths = [
        create_strip_image(
            "paracetamol_500mg.png",
            "Paracetamol 500mg Tablets",
            "Pain Relief & Antipyretic IP",
            "B.No: PCM2409A",
            "MFG: 08/2024",
            "EXP: 08/2028",
        ),
        create_strip_image(
            "amoxicillin_250mg.jpg",
            "Amoxicillin 250mg Capsules",
            "Broad Spectrum Antibiotic",
            "Batch No: AMX8821",
            "MFG. DATE: 15-01-2025",
            "EXP. DATE: 15-01-2027",
            bg_color=(245, 250, 247),
            accent_color=(16, 185, 129),
        ),
        create_strip_image(
            "cetirizine_10mg.png",
            "Cetirizine 10mg Tablets",
            "Antihistamine Allergy Relief",
            "LOT: CTZ5501",
            "MFG: 05/25",
            "EXP: 05/28",
            bg_color=(248, 250, 252),
            accent_color=(14, 116, 144),
        ),
        create_unclear_image("unclear_strip.png"),
    ]
    return paths


if __name__ == "__main__":
    created = generate_all_samples()
    for p in created:
        print("Generated:", p)
