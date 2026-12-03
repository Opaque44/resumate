"""Validation helpers for uploaded PDF files."""

import re
from pathlib import Path

from fastapi import UploadFile, status

ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_PDF_CONTENT_TYPES = {"application/pdf", "application/x-pdf"}
PDF_MAGIC_SIGNATURE = b"%PDF-"
READ_CHUNK_SIZE_BYTES = 64 * 1024  # 64 KB chunks to enforce size limits safely
MAX_FILENAME_LENGTH = 255


class FileValidationError(Exception):
    """Raised when an uploaded file fails validation checks."""

    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def sanitize_filename(filename: str | None) -> str:
    """Return a clean filename without path traversal, control chars, or excess length."""
    if not filename:
        return ""
    base_name = Path(filename).name
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", "", base_name).strip()
    if len(cleaned) > MAX_FILENAME_LENGTH:
        suffix = Path(cleaned).suffix[:10]
        cleaned = f"{cleaned[: MAX_FILENAME_LENGTH - len(suffix)]}{suffix}"
    return cleaned


async def read_and_validate_pdf_bytes(
    upload_file: UploadFile,
    max_size_bytes: int,
) -> tuple[str, bytes]:
    """Validate upload metadata, stream bytes with a strict cap, and verify PDF magic bytes.

    Reading in chunks prevents an oversized upload from exhausting server memory.
    """
    clean_name = sanitize_filename(upload_file.filename)
    if not clean_name:
        raise FileValidationError(
            "No file was provided. Please select a PDF resume to upload.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    extension = Path(clean_name).suffix.lower()
    if extension not in ALLOWED_PDF_EXTENSIONS:
        raise FileValidationError(
            "Invalid file extension. Only .pdf files are supported.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    content_type = (upload_file.content_type or "").split(";")[0].strip().lower()
    if content_type not in ALLOWED_PDF_CONTENT_TYPES:
        raise FileValidationError(
            "Invalid file content type. Please upload a valid PDF document (application/pdf).",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )

    chunks: list[bytes] = []
    total_bytes = 0

    while True:
        chunk = await upload_file.read(READ_CHUNK_SIZE_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_size_bytes:
            max_mb = max(1, max_size_bytes // (1024 * 1024))
            raise FileValidationError(
                f"File exceeds the maximum allowed size of {max_mb} MB.",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            )
        chunks.append(chunk)

    if total_bytes == 0:
        raise FileValidationError(
            "Uploaded PDF file is empty.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    pdf_bytes = b"".join(chunks)

    if not pdf_bytes.startswith(PDF_MAGIC_SIGNATURE):
        raise FileValidationError(
            "File content is not a valid PDF (missing %PDF- header signature).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    return clean_name, pdf_bytes
