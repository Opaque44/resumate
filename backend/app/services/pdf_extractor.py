"""In-memory PDF text extraction service using PyMuPDF."""

from dataclasses import dataclass

import pymupdf
from fastapi import status

DEFAULT_MAX_PDF_PAGES = 20
DEFAULT_MAX_EXTRACTED_CHARS = 100_000


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be opened, is encrypted, exceeds limits, or yields no text."""

    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class PdfExtractionResult:
    """Extracted text and metadata from a PDF document."""

    text: str
    page_count: int
    character_count: int


def extract_text_from_pdf(
    pdf_bytes: bytes,
    *,
    max_pages: int = DEFAULT_MAX_PDF_PAGES,
    max_extracted_chars: int = DEFAULT_MAX_EXTRACTED_CHARS,
) -> PdfExtractionResult:
    """Extract text from all pages of an in-memory PDF byte buffer.

    Enforces page count before extraction and bounds extracted text in memory.
    Never writes the PDF to disk and never logs extracted personal data.
    """
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise PdfExtractionError(
            "Unable to read the PDF file. It may be corrupted or malformed.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    try:
        if doc.needs_pass:
            raise PdfExtractionError(
                "Password-protected or encrypted PDFs are not supported. Please upload an unlocked PDF.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        page_count = doc.page_count
        if page_count <= 0:
            raise PdfExtractionError(
                "The uploaded PDF contains no pages.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if page_count > max_pages:
            raise PdfExtractionError(
                f"PDF exceeds the maximum allowed limit of {max_pages} pages.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        page_texts: list[str] = []
        accumulated_chars = 0

        for page in doc:
            text = page.get_text("text")
            if text:
                cleaned_page = text.strip()
                if cleaned_page:
                    accumulated_chars += len(cleaned_page)
                    if accumulated_chars > max_extracted_chars:
                        raise PdfExtractionError(
                            f"Extracted PDF text exceeds the maximum allowed limit of {max_extracted_chars:,} characters.",
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        )
                    page_texts.append(cleaned_page)

        combined_text = "\n\n".join(page_texts).strip()
        if not combined_text:
            raise PdfExtractionError(
                "No extractable text was found in this PDF. Scanned or image-only PDFs are not supported.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )

        return PdfExtractionResult(
            text=combined_text,
            page_count=page_count,
            character_count=len(combined_text),
        )
    except PdfExtractionError:
        raise
    except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
        raise PdfExtractionError(
            "Unable to extract text from the PDF. The file may be corrupted.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc
    finally:
        doc.close()
