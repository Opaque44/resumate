"""Tests for Phase 4 PDF upload validation and PyMuPDF text extraction."""

import json
import logging
from types import SimpleNamespace

import pymupdf
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.routes.resume import get_groq_client_factory
from app.services.groq_client import GroqClient


def _build_pdf_bytes(
    pages: list[str],
    *,
    password: str | None = None,
) -> bytes:
    """Create an in-memory PDF document for testing using PyMuPDF."""
    doc = pymupdf.open()
    try:
        for page_text in pages:
            page = doc.new_page()
            if page_text:
                page.insert_text((72, 72), page_text)

        if password:
            return doc.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw=f"{password}_owner",
                user_pw=password,
            )
        return doc.tobytes()
    finally:
        doc.close()


class _FakeCompletions:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def create(self, **kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=json.dumps(self._payload))
                )
            ]
        )


class _FakeGroqSdk:
    def __init__(self, payload: dict) -> None:
        self.chat = SimpleNamespace(completions=_FakeCompletions(payload))


def test_valid_pdf_extraction_succeeds(caplog) -> None:
    """Valid multi-page PDF returns extracted text, structured data, and logs no PII."""
    pdf_bytes = _build_pdf_bytes(
        [
            "Jane Doe\nEmail: jane@example.com\nPython Backend Engineer",
            "Projects:\nResuMate AI Assistant",
        ]
    )
    mock_structured = {
        "personal_info": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": None,
            "location": None,
            "professional_summary": "Python Backend Engineer",
        },
        "skills": {
            "general_skills": [],
            "programming_languages": ["Python"],
            "frameworks_and_tools": [],
        },
        "education": [],
        "work_experience": [],
        "projects": [
            {
                "project_name": "ResuMate AI Assistant",
                "description": None,
                "technologies_used": ["Python"],
            }
        ],
        "certifications": [],
    }

    app = create_app()
    app.dependency_overrides[get_groq_client_factory] = lambda: (
        lambda: GroqClient(
            api_key="mock-key",
            model="mock-model",
            sdk_client=_FakeGroqSdk(mock_structured),
        )
    )

    with caplog.at_level(logging.INFO):
        with TestClient(app) as client:
            response = client.post(
                "/api/resume/upload",
                files={"file": ("jane_resume.pdf", pdf_bytes, "application/pdf")},
            )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["filename"] == "jane_resume.pdf"
    assert payload["page_count"] == 2
    assert "Jane Doe" in payload["extracted_text"]
    assert "ResuMate AI Assistant" in payload["extracted_text"]
    assert payload["character_count"] == len(payload["extracted_text"])
    assert payload["structured_resume"]["personal_info"]["name"] == "Jane Doe"
    assert payload["structured_resume"]["projects"][0]["project_name"] == "ResuMate AI Assistant"
    assert "jane@example.com" not in caplog.text
    assert "Jane Doe" not in caplog.text


def test_missing_file_returns_validation_error() -> None:
    """Submitting without a file field returns HTTP 422."""
    app = create_app()
    with TestClient(app) as client:
        response = client.post("/api/resume/upload")

    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_wrong_extension_is_rejected() -> None:
    """Non-.pdf filename extension returns HTTP 400."""
    pdf_bytes = _build_pdf_bytes(["Sample text"])
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("resume.txt", pdf_bytes, "application/pdf")},
        )

    assert response.status_code == 400
    assert "extension" in response.json()["detail"].lower()


def test_wrong_content_type_is_rejected() -> None:
    """Non-PDF content type returns HTTP 415."""
    pdf_bytes = _build_pdf_bytes(["Sample text"])
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("resume.pdf", pdf_bytes, "text/plain")},
        )

    assert response.status_code == 415
    assert "content type" in response.json()["detail"].lower()


def test_empty_file_is_rejected() -> None:
    """Zero-byte file returns HTTP 400."""
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_oversized_file_is_rejected() -> None:
    """Upload exceeding MAX_UPLOAD_SIZE_MB returns HTTP 413."""
    settings = Settings(max_upload_size_mb=1)
    app = create_app(settings_override=settings)
    oversized_bytes = b"%PDF-1.4\n" + (b"A" * (1024 * 1024 + 128))

    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("large.pdf", oversized_bytes, "application/pdf")},
        )

    assert response.status_code == 413
    assert "maximum allowed size" in response.json()["detail"].lower()


def test_invalid_pdf_signature_is_rejected() -> None:
    """File missing the %PDF- magic header returns HTTP 400."""
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("fake.pdf", b"Not really a PDF file", "application/pdf")},
        )

    assert response.status_code == 400
    assert "signature" in response.json()["detail"].lower()


def test_corrupted_pdf_is_rejected() -> None:
    """Corrupted bytes with a %PDF- header return HTTP 400."""
    app = create_app()
    corrupted_bytes = b"%PDF-1.4\n1 0 obj\n<< /Broken >>\n%%EOF"
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("corrupted.pdf", corrupted_bytes, "application/pdf")},
        )

    assert response.status_code == 400
    assert "corrupted" in response.json()["detail"].lower()


def test_password_protected_pdf_is_rejected() -> None:
    """Encrypted/password-protected PDF returns HTTP 400."""
    encrypted_pdf = _build_pdf_bytes(["Secret Resume"], password="my-password")
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("locked.pdf", encrypted_pdf, "application/pdf")},
        )

    assert response.status_code == 400
    assert "password-protected" in response.json()["detail"].lower()


def test_pdf_without_extractable_text_is_rejected() -> None:
    """Blank or image-only PDF with zero extractable text returns HTTP 422."""
    blank_pdf = _build_pdf_bytes([""])
    app = create_app()
    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("blank.pdf", blank_pdf, "application/pdf")},
        )

    assert response.status_code == 422
    assert "no extractable text" in response.json()["detail"].lower()
