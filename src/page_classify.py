"""저문자 쪽 BLANK / DIVIDER / CONTENT_IMAGE 분류 (PyMuPDF 렌더·객체)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Literal

import pymupdf

PageClass = Literal["BLANK", "DIVIDER", "CONTENT_IMAGE"]

# 비백색 픽셀 비율 < 0.5% → 거의 흰 쪽
BLANK_MAX_NONWHITE = 0.005
# 이미지·도표 의심
CONTENT_MIN_NONWHITE = 0.015
CONTENT_MIN_IMAGES = 1
CONTENT_MIN_DRAWINGS = 25


def _nonwhite_ratio(pix: pymupdf.Pixmap, step: int = 8) -> float:
    n = pix.width * pix.height
    if n == 0:
        return 0.0
    samples = pix.samples
    stride = 3 * step
    non_white = 0
    counted = 0
    for i in range(0, len(samples), stride):
        r, g, b = samples[i], samples[i + 1], samples[i + 2]
        counted += 1
        if r < 245 or g < 245 or b < 245:
            non_white += 1
    return non_white / max(counted, 1)


def quick_ocr_snippet(page: pymupdf.Page, dpi: int = 96, max_chars: int = 200) -> str:
    zoom = dpi / 72.0
    mat = pymupdf.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=False)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        png_path = Path(tmp.name)
    try:
        pix.save(png_path)
        proc = subprocess.run(
            ["tesseract", str(png_path), "stdout", "-l", "kor+eng", "--psm", "6"],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return ""
        return proc.stdout.strip()[:max_chars]
    finally:
        png_path.unlink(missing_ok=True)


def classify_page(
    page: pymupdf.Page,
    char_count: int,
    text: str,
    *,
    preview_dpi: int = 96,
    ocr_probe: bool = True,
) -> PageClass:
    zoom = preview_dpi / 72.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    ratio = _nonwhite_ratio(pix)
    n_images = len(page.get_images(full=True))
    n_draw = len(page.get_drawings())

    if ratio < BLANK_MAX_NONWHITE and n_images == 0 and n_draw < 8:
        return "BLANK"

    t = text.strip()
    if (
        n_images == 0
        and ratio < 0.03
        and char_count > 0
        and len(t) < 120
        and "\n" not in t[:80]
    ):
        return "DIVIDER"

    if n_images >= CONTENT_MIN_IMAGES or ratio >= CONTENT_MIN_NONWHITE:
        if ocr_probe:
            snip = quick_ocr_snippet(page, dpi=preview_dpi)
            if len(snip.strip()) >= 40:
                return "CONTENT_IMAGE"
        else:
            return "CONTENT_IMAGE"

    if n_draw >= CONTENT_MIN_DRAWINGS and ratio >= 0.008:
        if ocr_probe:
            snip = quick_ocr_snippet(page, dpi=preview_dpi)
            if len(snip.strip()) >= 35:
                return "CONTENT_IMAGE"
        return "CONTENT_IMAGE"

    if char_count == 0 and n_images == 0 and ratio < 0.012:
        return "BLANK"

    if ocr_probe and char_count < 20:
        snip = quick_ocr_snippet(page, dpi=preview_dpi)
        alpha = sum(1 for c in snip if c.isalnum() or "\uac00" <= c <= "\ud7a3")
        if alpha >= 30:
            return "CONTENT_IMAGE"
        if snip.strip() and len(snip.strip()) < 80:
            return "DIVIDER"

    return "DIVIDER"