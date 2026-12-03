"""Tests for Phase 4 PDF upload validation and PyMuPDF text extraction."""

import asyncio
import json
import logging
import threading
from types import SimpleNamespace

import httpx
import pymupdf
from fastapi.concurrency import run_in_threadpool as real_run_in_threadpool
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.routes import resume as resume_routes
from app.routes.resume import get_groq_client_factory
from app.services.groq_client import GroqClient
from app.services.pdf_extractor import extract_text_from_pdf
from app.services.resume_parser import parse_resume_text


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


def _minimal_structured_payload(name: str = "Threadpool Candidate") -> dict:
    return {
        "personal_info": {
            "name": name,
            "email": "candidate@example.com",
            "phone": None,
            "location": None,
            "professional_summary": None,
        },
        "skills": {
            "general_skills": [],
            "programming_languages": ["Python"],
            "frameworks_and_tools": [],
        },
        "education": [],
        "work_experience": [],
        "projects": [],
        "certifications": [],
    }


def test_upload_invokes_run_in_threadpool_for_extract_and_parse(monkeypatch) -> None:
    """Upload endpoint offloads both PDF extraction and Groq parsing via run_in_threadpool."""
    offloaded_funcs: list[object] = []

    async def _recording_threadpool(func, *args, **kwargs):
        offloaded_funcs.append(func)
        return await real_run_in_threadpool(func, *args, **kwargs)

    monkeypatch.setattr(resume_routes, "run_in_threadpool", _recording_threadpool)

    pdf_bytes = _build_pdf_bytes(["Threadpool Candidate\nPython Developer"])
    app = create_app()
    app.dependency_overrides[get_groq_client_factory] = lambda: (
        lambda: GroqClient(
            api_key="mock-key",
            model="mock-model",
            sdk_client=_FakeGroqSdk(_minimal_structured_payload()),
        )
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/resume/upload",
            files={"file": ("threadpool.pdf", pdf_bytes, "application/pdf")},
        )

    assert response.status_code == 200
    assert offloaded_funcs == [extract_text_from_pdf, parse_resume_text]


def test_upload_does_not_block_event_loop_during_slow_groq_parse() -> None:
    """Slow synchronous Groq parsing runs on a worker thread so concurrent requests proceed."""
    started_event = threading.Event()
    release_event = threading.Event()
    worker_thread_ids: list[int] = []
    event_loop_thread_ids: list[int] = []

    class _SlowCompletions:
        def create(self, **kwargs):
            worker_thread_ids.append(threading.get_ident())
            started_event.set()
            assert release_event.wait(timeout=5.0)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(_minimal_structured_payload())
                        )
                    )
                ]
            )

    slow_sdk = SimpleNamespace(chat=SimpleNamespace(completions=_SlowCompletions()))
    pdf_bytes = _build_pdf_bytes(["Threadpool Candidate\nPython Developer"])

    app = create_app()
    app.dependency_overrides[get_groq_client_factory] = lambda: (
        lambda: GroqClient(
            api_key="mock-key",
            model="mock-model",
            sdk_client=slow_sdk,
        )
    )

    async def _run_concurrent_check() -> None:
        event_loop_thread_ids.append(threading.get_ident())
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            upload_task = asyncio.create_task(
                client.post(
                    "/api/resume/upload",
                    files={"file": ("concurrent.pdf", pdf_bytes, "application/pdf")},
                )
            )

            # Polling asynchronously succeeds only if the event loop stays responsive.
            for _ in range(200):
                if started_event.is_set():
                    break
                await asyncio.sleep(0.01)

            assert started_event.is_set(), "Background upload never reached Groq parse."

            try:
                health_response = await asyncio.wait_for(
                    client.get("/api/health"),
                    timeout=1.0,
                )
                assert health_response.status_code == 200
                assert health_response.json()["status"] == "ok"
            finally:
                release_event.set()

            upload_response = await asyncio.wait_for(upload_task, timeout=5.0)
            assert upload_response.status_code == 200
            assert upload_response.json()["success"] is True

    asyncio.run(_run_concurrent_check())
    assert len(worker_thread_ids) == 1
    assert worker_thread_ids[0] != event_loop_thread_ids[0]
