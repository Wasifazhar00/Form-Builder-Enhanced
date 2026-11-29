from __future__ import annotations

import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import fitz

from formbuilder.template import make_field, source_as_pdf_bytes

LABEL_RULES: list[tuple[re.Pattern[str], str, str, tuple[float, float]]] = [
    (
        re.compile(
            r"\b(account\s+title|account\s+holder|customer\s+name|full\s+name|"
            r"applicant\s+name|depositor\s+name|name)\b",
            re.I,
        ),
        "customer_name", "text", (190, 22),
    ),
    (
        re.compile(r"\b(account\s+(number|no\.?|#)|a/c\s*(number|no\.?|#)|iban)\b", re.I),
        "account_number", "text", (170, 22),
    ),
    (
        re.compile(r"\b(cnic|national\s+id|identity\s+card|id\s+number)\b", re.I),
        "cnic", "text", (150, 22),
    ),
    (
        re.compile(
            r"\b(mobile\s+(number|no\.?|#)|phone\s+(number|no\.?|#)|"
            r"contact\s+(number|no\.?|#)|mobile|telephone)\b",
            re.I,
        ),
        "mobile_number", "text", (150, 22),
    ),
    (re.compile(r"\b(email\s+address|email)\b", re.I), "email_address", "text", (190, 22)),
    (
        re.compile(r"\b(date\s+of\s+birth|date\s+of\s+application|application\s+date|date|dob)\b", re.I),
        "date_of_application", "text", (120, 22),
    ),
    (
        re.compile(r"\b(initial\s+deposit|deposit\s+amount|amount|deposit)\b", re.I),
        "initial_deposit", "text", (145, 22),
    ),
    (
        re.compile(r"\b(residential\s+address|permanent\s+address|mailing\s+address|address)\b", re.I),
        "residential_address", "text", (230, 26),
    ),
    (re.compile(r"\b(city|town)\b", re.I), "city", "text", (130, 22)),
    (re.compile(r"\b(branch\s+name|branch)\b", re.I), "branch", "text", (150, 22)),
    (re.compile(r"\b(signature|sign\s+here)\b", re.I), "signature_image", "signature", (180, 42)),
]


def _configure_tesseract() -> bool:
    """Find a local Tesseract install or the copy bundled in the Windows executable."""
    bundled_root = Path(getattr(sys, "_MEIPASS", "")) / "tesseract"
    bundled_exe = bundled_root / "tesseract.exe"
    if bundled_exe.is_file():
        os.environ["PATH"] = str(bundled_root) + os.pathsep + os.environ.get("PATH", "")
        tessdata = bundled_root / "tessdata"
        if tessdata.is_dir():
            os.environ["TESSDATA_PREFIX"] = str(tessdata)
        return True
    configured_dir = os.environ.get("TESSERACT_DIR", "").strip()
    if configured_dir:
        configured_root = Path(configured_dir)
        configured_exe = configured_root / "tesseract.exe"
        if configured_exe.is_file():
            os.environ["PATH"] = str(configured_root) + os.pathsep + os.environ.get("PATH", "")
            tessdata = configured_root / "tessdata"
            if tessdata.is_dir():
                os.environ["TESSDATA_PREFIX"] = str(tessdata)
            return True

    installed = shutil.which("tesseract")
    if installed:
        return True
    standard_windows_exe = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    if standard_windows_exe.is_file():
        root = standard_windows_exe.parent
        os.environ["PATH"] = str(root) + os.pathsep + os.environ.get("PATH", "")
        tessdata = root / "tessdata"
        if tessdata.is_dir():
            os.environ["TESSDATA_PREFIX"] = str(tessdata)
        return True
    return False


def _pdf_rect_to_top_left(rect: tuple[float, float, float, float], page_height: float) -> list[float]:
    x0, y0, x1, y1 = rect
    return [float(x0), float(page_height - y1), float(x1), float(page_height - y0)]


def _guess_key(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
    for pattern, key, _, _ in LABEL_RULES:
        if pattern.search(cleaned):
            return key
    return re.sub(r"\s+", "_", cleaned) or ""


def _overlaps(a: list[float], b: list[float]) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    iw = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    ih = max(0.0, min(ay1, by1) - max(ay0, by0))
    intersection = iw * ih
    smaller = min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0))
    return smaller > 0 and intersection / smaller > 0.45


def _line_words(words: list[tuple[Any, ...]]) -> dict[tuple[int, int], list[tuple[Any, ...]]]:
    grouped: dict[tuple[int, int], list[tuple[Any, ...]]] = defaultdict(list)
    for word in words:
        if len(word) >= 7:
            grouped[(int(word[5]), int(word[6]))].append(word)
    return grouped


def _label_proposals(page: fitz.Page, page_index: int, *, ocr_available: bool) -> tuple[list[dict[str, Any]], bool]:
    words = page.get_text("words")
    ocr_used = False
    if not words and ocr_available:
        try:
            text_page = page.get_textpage_ocr(language="eng", dpi=260, full=True)
            words = page.get_text("words", textpage=text_page)
            ocr_used = bool(words)
        except Exception:
            words = []

    candidates: list[dict[str, Any]] = []
    for line_words in _line_words(words).values():
        line_words.sort(key=lambda item: float(item[0]))
        # Ignore long paragraphs and dense disclaimer lines.
        if len(line_words) > 9:
            continue
        line_text = " ".join(str(item[4]) for item in line_words)
        for pattern, data_key, field_type, size in LABEL_RULES:
            if not pattern.search(line_text):
                continue
            left = min(float(item[0]) for item in line_words)
            top = min(float(item[1]) for item in line_words)
            right = max(float(item[2]) for item in line_words)
            bottom = max(float(item[3]) for item in line_words)
            field_width, field_height = size
            line_center = (top + bottom) / 2.0
            available_right = page.rect.width - right - 10.0
            if available_right >= 55.0:
                x0 = min(page.rect.width - 8.0, right + 8.0)
                width = min(field_width, page.rect.width - 8.0 - x0)
                y0 = max(0.0, line_center - field_height / 2.0)
                x1 = x0 + width
                y1 = min(page.rect.height, y0 + field_height)
            else:
                x0 = max(8.0, left)
                y0 = min(page.rect.height - field_height - 4.0, bottom + 4.0)
                x1 = min(page.rect.width - 8.0, x0 + field_width)
                y1 = min(page.rect.height - 4.0, y0 + field_height)
            if x1 <= x0 or y1 <= y0 or x1 - x0 < 45 or y1 - y0 < 8:
                continue
            candidates.append(
                make_field(
                    page=page_index,
                    rect=[x0, y0, x1, y1],
                    label=data_key.replace("_", " ").title(),
                    data_key=data_key,
                    field_type=field_type,
                    confidence=0.62 if ocr_used else 0.76,
                    source="Local Tesseract OCR" if ocr_used else "PDF text layer",
                )
            )
            break
    return candidates, ocr_used


def detect_fields(source_path: str | Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Propose editable overlay boxes using AcroForms, vector geometry, text and local OCR."""
    pdf_bytes = source_as_pdf_bytes(source_path)
    messages: list[str] = []
    candidates: list[dict[str, Any]] = []
    ocr_available = _configure_tesseract()

    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
        try:
            import acroforge as af
        except ImportError:
            messages.append("AcroForge is not installed; existing AcroForm detection is unavailable.")
        else:
            try:
                existing_specs = af.read_fields(pdf_bytes)
            except Exception as exc:
                messages.append(f"Existing AcroForm reading skipped: {exc}")
                existing_specs = []
            for spec in existing_specs:
                page_no = int(spec.page)
                if not 0 <= page_no < document.page_count:
                    continue
                rect = _pdf_rect_to_top_left(spec.rect, document[page_no].rect.height)
                field_type = "checkbox" if str(spec.type.value) == "checkbox" else "text"
                candidates.append(
                    make_field(
                        page=page_no,
                        rect=rect,
                        label=str(spec.name),
                        data_key=_guess_key(str(spec.name)),
                        field_type=field_type,
                        confidence=1.0,
                        source="Existing AcroForm",
                    )
                )
            try:
                manifest = af.detect(pdf_bytes)
            except Exception as exc:
                messages.append(f"AcroForge geometry detection skipped: {exc}")
            else:
                for spec in manifest.fields:
                    page_no = int(spec.page)
                    if not 0 <= page_no < document.page_count:
                        continue
                    rect = _pdf_rect_to_top_left(spec.rect, document[page_no].rect.height)
                    field_type = "checkbox" if str(spec.type.value) == "checkbox" else "text"
                    candidate = make_field(
                        page=page_no,
                        rect=rect,
                        label=str(spec.name),
                        data_key=_guess_key(str(spec.name)),
                        field_type=field_type,
                        confidence=float(spec.confidence),
                        source="AcroForge vector geometry",
                    )
                    if not any(
                        old["page"] == page_no and _overlaps(old["rect"], rect)
                        for old in candidates
                    ):
                        candidates.append(candidate)

        pages_without_text = []
        ocr_pages = 0
        for page_no, page in enumerate(document):
            proposals, ocr_used = _label_proposals(
                page, page_no, ocr_available=ocr_available
            )
            if ocr_used:
                ocr_pages += 1
            if not page.get_text("words") and not ocr_used:
                pages_without_text.append(page_no + 1)
            for proposal in proposals:
                if not any(
                    old["page"] == page_no and _overlaps(old["rect"], proposal["rect"])
                    for old in candidates
                ):
                    candidates.append(proposal)

    if pages_without_text and not ocr_available:
        messages.append(
            "Some pages are scanned images and no OCR engine was found. "
            "The Windows download includes offline English OCR; restart with that build."
        )
    elif pages_without_text:
        messages.append(
            "Some scanned pages did not yield readable text. Improve scan quality or place boxes manually."
        )
    if ocr_pages:
        messages.append(f"Local OCR read text on {ocr_pages} scanned page(s).")
    if not candidates:
        messages.append(
            "No field labels were detected. Try a clearer scan, check that labels are readable, "
            "or add boxes manually."
        )
    else:
        messages.append(
            "Detection created suggestions only. Check every blue box against the printed form "
            "before saving or generating a bank document."
        )
    return candidates, messages
