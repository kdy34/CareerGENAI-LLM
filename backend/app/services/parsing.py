"""Upload validation and text extraction. Files are processed in memory and never stored."""

from __future__ import annotations

import io
import logging
import re
import zipfile
from dataclasses import dataclass

from app.core.errors import AppError

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt")


@dataclass(frozen=True)
class ExtractedText:
    text: str
    truncated: bool


def _extension(filename: str) -> str:
    name = filename.lower().strip()
    for ext in ALLOWED_EXTENSIONS:
        if name.endswith(ext):
            return ext
    if name.endswith(".doc"):
        raise AppError(
            415,
            "unsupported_type",
            "Old .doc files aren't supported. Save your résumé as PDF or DOCX.",
        )
    raise AppError(415, "unsupported_type", "Please upload a PDF, DOCX or TXT file.")


def _check_signature(ext: str, data: bytes) -> None:
    if ext == ".pdf" and not data.lstrip()[:5] == b"%PDF-":
        raise AppError(415, "invalid_file", "This file is not a valid PDF.")
    if ext == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise AppError(415, "invalid_file", "This file is not a valid DOCX document.")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise AppError(415, "invalid_file", "This file is not a valid DOCX document.")
        except zipfile.BadZipFile as exc:
            raise AppError(415, "invalid_file", "This file is not a valid DOCX document.") from exc
    if ext == ".txt" and b"\x00" in data[:4096]:
        raise AppError(415, "invalid_file", "This doesn't look like a plain-text file.")


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise AppError(
                422,
                "encrypted_pdf",
                "This PDF is password-protected. Please upload an unlocked copy.",
            )
        return "\n".join((page.extract_text() or "") for page in reader.pages[:10])
    except AppError:
        raise
    except Exception as exc:
        logger.warning("pdf_parse_failed", extra={"error_type": type(exc).__name__})
        raise AppError(
            422, "unreadable_file", "We couldn't read this PDF. Try a DOCX version."
        ) from exc


def _docx_text(data: bytes) -> str:
    from docx import Document

    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        logger.warning("docx_parse_failed", extra={"error_type": type(exc).__name__})
        raise AppError(422, "unreadable_file", "We couldn't read this DOCX file.") from exc
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(lines)


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text(
    filename: str, data: bytes, *, max_bytes: int, max_chars: int, min_chars: int
) -> ExtractedText:
    if not data:
        raise AppError(422, "empty_file", "The uploaded file is empty.")
    if len(data) > max_bytes:
        raise AppError(
            413, "file_too_large", f"The file is larger than {max_bytes // (1024 * 1024)} MB."
        )
    ext = _extension(filename)
    _check_signature(ext, data)

    if ext == ".pdf":
        raw = _pdf_text(data)
    elif ext == ".docx":
        raw = _docx_text(data)
    else:
        raw = data.decode("utf-8", errors="replace")

    text = _clean(raw)
    if len(text) < min_chars:
        raise AppError(
            422,
            "no_text",
            "We couldn't find readable text in this file. If it's a scanned PDF, "
            "upload a text-based PDF or a DOCX instead.",
        )
    truncated = len(text) > max_chars
    return ExtractedText(text=text[:max_chars], truncated=truncated)
