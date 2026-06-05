"""Text extraction from various file formats.

Supports: PDF, DOCX, PPTX, XLSX, CSV, TXT/MD/code, images (OCR),
and compressed archives (ZIP, TAR, RAR).
"""

import io
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_text(file_path: Path, max_chars: int = 10000) -> Optional[str]:
    """Extract readable text from a file.

    Args:
        file_path: Path to the file.
        max_chars: Maximum characters to return (prevents OOM on huge files).

    Returns:
        Extracted text string, or None if extraction fails.
    """
    if not file_path.exists():
        return None

    suffix = file_path.suffix.lower()

    try:
        if suffix == ".pdf":
            text = _extract_pdf(file_path)
        elif suffix in (".docx", ".doc"):
            text = _extract_docx(file_path)
        elif suffix in (".pptx", ".ppt"):
            text = _extract_pptx(file_path)
        elif suffix in (".xlsx", ".xls"):
            text = _extract_xlsx(file_path)
        elif suffix == ".csv":
            text = _extract_text_file(file_path)
        elif suffix in _ARCHIVE_SUFFIXES:
            text = _extract_archive(file_path, max_chars)
        elif suffix in _TEXT_SUFFIXES:
            text = _extract_text_file(file_path)
        elif suffix in _IMAGE_SUFFIXES:
            text = _extract_image_ocr(file_path)
        else:
            return None
    except Exception:
        return None

    if text:
        text = text.strip()
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[... content truncated ...]"
    return text or None


# ---------------------------------------------------------------------------
# Format support tables
# ---------------------------------------------------------------------------

_TEXT_SUFFIXES = {
    ".txt", ".md", ".py", ".js", ".ts", ".json", ".yaml", ".yml",
    ".html", ".htm", ".xml", ".css", ".java", ".c", ".cpp", ".h",
    ".rs", ".go", ".rb", ".php", ".sh", ".bat", ".ps1",
    ".toml", ".ini", ".cfg", ".conf", ".log", ".sql",
}

_ARCHIVE_SUFFIXES = {".zip", ".tar", ".gz", ".rar", ".7z"}

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}


# ---------------------------------------------------------------------------
# Individual extractors
# ---------------------------------------------------------------------------

def _extract_pdf(path: Path) -> str:
    """Extract text from PDF using pdfplumber."""
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def _extract_docx(path: Path) -> str:
    """Extract text from Word documents."""
    from docx import Document

    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def _extract_pptx(path: Path) -> str:
    """Extract text from PowerPoint presentations."""
    from pptx import Presentation

    prs = Presentation(str(path))
    parts: list[str] = []
    for i, slide in enumerate(prs.slides, 1):
        slide_texts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = para.text.strip()
                    if t:
                        slide_texts.append(t)
        if slide_texts:
            parts.append(f"--- Slide {i} ---\n" + "\n".join(slide_texts))
    return "\n\n".join(parts)


def _extract_xlsx(path: Path) -> str:
    """Extract text from Excel spreadsheets."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    parts: list[str] = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows: list[str] = []
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            if any(cells):  # skip entirely empty rows
                rows.append(" | ".join(cells))
        if rows:
            parts.append(f"--- Sheet: {sheet_name} ---\n" + "\n".join(rows[:200]))
            # Limit to 200 rows per sheet to keep it reasonable
    wb.close()
    return "\n\n".join(parts)


def _extract_text_file(path: Path) -> str:
    """Read plain text files with encoding detection."""
    # Try UTF-8 first, fall back to common encodings
    encodings = ["utf-8", "gbk", "gb2312", "latin-1", "cp1252"]
    for enc in encodings:
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    # Last resort: read as bytes and decode with replacement
    raw = path.read_bytes()
    return raw.decode("utf-8", errors="replace")


def _extract_archive(path: Path, max_chars: int) -> str:
    """Extract and recursively read files inside an archive."""
    suffix = path.suffix.lower()
    tmpdir = tempfile.mkdtemp(prefix="fo_archive_")

    try:
        # Extract based on format
        if suffix == ".zip":
            import zipfile
            with zipfile.ZipFile(path, "r") as zf:
                zf.extractall(tmpdir)
        elif suffix in (".tar", ".gz"):
            import tarfile
            # .gz alone might be gzip without tar — handle gracefully
            try:
                with tarfile.open(path, "r:*") as tf:
                    tf.extractall(tmpdir)
            except tarfile.ReadError:
                # Single gzip file, read directly
                return _extract_text_file(path)
        elif suffix == ".rar":
            import rarfile
            with rarfile.RarFile(path, "r") as rf:
                rf.extractall(tmpdir)
        elif suffix == ".7z":
            return _extract_7z(path, tmpdir, max_chars)
        else:
            return ""

        # Recursively read extracted files
        return _read_directory_text(tmpdir, max_chars)

    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _extract_7z(path: Path, tmpdir: str, max_chars: int) -> str:
    """Extract 7z archives using the command-line tool if available."""
    import subprocess

    try:
        subprocess.run(
            ["7z", "x", str(path), f"-o{tmpdir}", "-y"],
            capture_output=True, timeout=60, check=True,
        )
        return _read_directory_text(tmpdir, max_chars)
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return f"[7z archive: {path.name} — install '7z' command-line tool to extract]"


def _read_directory_text(root: str, max_chars: int) -> str:
    """Read text from all supported files in a directory tree."""
    parts: list[str] = []
    total = 0

    for dirpath, _, filenames in os.walk(root):
        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            # Skip hidden files and system junk
            if fname.startswith("."):
                continue

            rel = fpath.relative_to(root)
            text = extract_text(fpath, max_chars=5000)
            if text:
                header = f"=== {rel} ==="
                parts.append(header)
                parts.append(text)
                total += len(text)
                if total >= max_chars:
                    parts.append("\n[... archive content truncated ...]")
                    break
        if total >= max_chars:
            break

    return "\n\n".join(parts)


def _extract_image_ocr(path: Path) -> str:
    """Extract text from images using Tesseract OCR (optional)."""
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        return f"[Image: {path.name} — install pytesseract for OCR support]"

    try:
        img = Image.open(path)
        text = pytesseract.image_to_string(img, lang="chi_sim+eng")
        return text if text.strip() else f"[Image: {path.name} — no text detected]"
    except Exception:
        return f"[Image: {path.name} — OCR failed]"
