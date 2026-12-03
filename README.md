# ResuMate

**Full-stack AI resume analyzer, deterministic ATS & job-match evaluator, and resume-grounded assistant.**

[![CI](https://github.com/Opaque44/resumate/actions/workflows/ci.yml/badge.svg)](https://github.com/Opaque44/resumate/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite 6](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

**Live Demo:** [https://resumate-beige-chi.vercel.app](https://resumate-beige-chi.vercel.app)<br>
**Backend Health Check:** [https://resumate-backend-2hwo.onrender.com/api/health](https://resumate-backend-2hwo.onrender.com/api/health)<br>
**Source Repository:** [https://github.com/Opaque44/resumate](https://github.com/Opaque44/resumate)

---

## Table of Contents

- [Overview & Problem Statement](#overview--problem-statement)
- [Implemented Features](#implemented-features)
- [Engineering Design Decisions](#engineering-design-decisions)
- [Technology Stack](#technology-stack)
- [Architecture & Request Flow](#architecture--request-flow)
- [Project Structure](#project-structure)
- [Live Deployment](#live-deployment)
- [Local Development Setup](#local-development-setup)
- [Docker Setup](#docker-setup)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [CI/CD & Testing](#cicd--testing)
- [Security Controls & Known Limitations](#security-controls--known-limitations)

---

## Overview & Problem Statement

Job seekers frequently face three problems when preparing applications:

1. They cannot see how automated parsers extract structured data from their PDF resume.
2. Generic AI resume reviewers often produce inconsistent scores or fabricate qualifications not present on the resume.
3. Comparing a resume against a target job description requires identifying exact skill gaps, experience alignment, and missing domain keywords without misleading false matches.

ResuMate solves this by combining **in-memory PDF text extraction** (PyMuPDF), **schema-validated structured parsing** (Pydantic v2 + Groq API), **100% deterministic Python scoring engines** for ATS compatibility and job description matching, and a **resume-grounded AI chatbot**—without permanently storing uploaded PDFs.

---

## Implemented Features

1. **PDF Resume Upload & AI Parsing**
   - Drag-and-drop or file-picker PDF uploads validated by `.pdf` extension, MIME type, streaming byte size (`MAX_UPLOAD_SIZE_MB`), `%PDF-` magic signature, page ceiling (`MAX_PDF_PAGES`), and extracted character limit (`MAX_EXTRACTED_CHARS`).
   - Extracts text strictly in memory via PyMuPDF and parses structured fields into a strict Pydantic `ResumeData` schema via Groq.

2. **Structured Resume Dashboard**
   - Displays parsed personal information, professional summary, categorized skills (`programming_languages`, `frameworks_and_tools`, `general_skills`), work experience, projects, education, certifications, and an expandable raw extracted text preview.
   - Missing fields render honestly as empty/not provided rather than placeholder content.

3. **ATS Compatibility Score Analyzer**
   - Computes an objective `0–100` score in Python across 8 categories totaling 100 points:
     - Contact Information Completeness (`12`)
     - Professional Summary Presence (`8`)
     - Resume Section Completeness (`15`)
     - Skills Section Completeness (`15`)
     - Work Experience & Project Descriptions (`20`)
     - Education & Certifications (`10`)
     - Formatting & Text-Extraction Quality (`10`)
     - Measurable Achievements & Action Language (`10`)
   - Maps scores to `Strong` (`>= 75`), `Good` (`>= 50`), or `Needs Improvement` (`< 50`) bands with expandable category breakdowns, strengths, gaps, and an explicit estimation disclaimer.
   - Freshers are scored fairly: projects count as practical experience, and optional certifications never penalize complete education sections.
   - Optionally attaches qualitative feedback from Groq; if Groq is unavailable or errors, the full objective breakdown is still returned with `ai_feedback_status: "unavailable"`.

4. **Job Description Matching**
   - Reuses the active uploaded resume session to compare against a pasted job description (with optional `job_title` and `company_name`) across 4 weighted categories totaling 100 points:
     - **Skills Alignment (`45` pts):** Weights required skills (`2x`) higher than preferred skills (`1x`), separates exact vs. conservative partial matches (e.g., `SQL` ↔ `PostgreSQL`), and blocks false positives such as `Java` ↔ `JavaScript` or `Docker` ↔ `Kubernetes`.
     - **Experience Comparison (`25` pts):** Distinguishes professional employment from internships/projects, merges overlapping employment date ranges, and avoids penalizing when a posting does not specify years of experience.
     - **Education Comparison (`15` pts):** Recognizes equivalent and higher qualifications (e.g., `M.Tech` satisfies `Bachelor's`) and avoids penalizing when unspecified.
     - **JD Keyword Coverage (`15` pts):** Evaluates role-specific terminology and responsibilities while excluding skills already scored in Skills Alignment to prevent double-counting.
   - Optionally attaches Groq qualitative interpretation with graceful fallback (`ai_status: "unavailable"`).

5. **Resume-Grounded AI Chatbot & Session Lifecycle**
   - Answers questions strictly from the active session's uploaded resume while maintaining per-session conversation history on the backend (`MAX_CHAT_HISTORY`), ignoring client-supplied history payloads.
   - Each upload issues a UUID4 session stored in server RAM with sliding TTL inactivity expiration (`SESSION_TTL_MINUTES`), capacity enforcement (`MAX_SESSIONS`), cached ATS/job-match results (`?refresh=true` bypasses cache), and manual session deletion (`DELETE /api/resume/{session_id}`).

---

## Engineering Design Decisions

* **Deterministic Scoring vs. LLM Qualitative Insights:** Numeric ATS Compatibility (`0–100`) and Job Match (`0–100`) scores are computed solely in Python ([ats_scorer.py](backend/app/services/ats_scorer.py), [job_matcher.py](backend/app/services/job_matcher.py)). Groq is restricted to structured extraction, grounded Q&A, and qualitative commentary (`ats_advisor.py`, `job_match_advisor.py`) and can never alter numeric scores. This guarantees reproducible scores, eliminates LLM arithmetic drift, and keeps core analysis working even if the Groq API is unavailable.
* **Conservative Skill & Date Matching:** Partial skill matching uses an explicit compatibility map rather than naive substring matching, preventing misleading cross-language or cross-tool matches. Employment duration calculation merges overlapping date ranges instead of summing concurrent roles twice.
* **Backend-Managed Session History & Boundary Isolation:** Chat history lives on the backend rather than trusting client-posted history arrays, and untrusted inputs (extracted resume text, serialized structured resume JSON, user chat questions, and job descriptions) are stripped of colliding tags and wrapped in XML-style boundary delimiters (`<resume_text>`, `<structured_resume>`, `<user_question>`, `<job_description>`) before reaching the model.
* **Stateless Disk Footprint:** Uploaded PDFs are validated and parsed from memory buffers without writing user files to disk or storing resume PII in a database. Because session state resides in process RAM, the API explicitly enforces single-worker execution (`--workers 1`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 6, React Router 7, JavaScript, CSS |
| **Backend** | Python 3.12, FastAPI, Uvicorn (`--workers 1`), Pydantic v2, Pydantic Settings |
| **AI Provider** | Groq Python SDK (`groq`), Groq API (`GROQ_MODEL` configurable via env) |
| **PDF Engine** | PyMuPDF (`pymupdf`) |
| **Tooling & QA** | `uv` (`uv.lock`), `npm` (`package-lock.json`), `pytest`, `httpx`, `ruff`, `eslint`, `pip-audit`, `npm audit` |
| **Containers & CI** | Docker, Docker Compose, Nginx (`nginxinc/nginx-unprivileged:alpine`), GitHub Actions |
| **Production Hosting** | Vercel (Frontend SPA), Render (FastAPI Backend) |

---

## Architecture & Request Flow

### Production Environment (Vercel + Render over HTTPS)

```text
Browser (HTTPS)
   │
   ▼
[Vercel Static SPA]  (React 19 + Vite build, VITE_API_URL -> Render URL)
   │
   │ HTTPS JSON & multipart/form-data (CORS restricted to Vercel origin)
   ▼
[Render Web Service: FastAPI + Uvicorn (--workers 1)]
   ├── Middleware: JsonBodySizeLimitMiddleware (128 KB), SecurityHeadersMiddleware, CORSMiddleware
   ├── routes/   -> health, resume (upload/delete), ats, job_match, chat
   ├── schemas/  -> Pydantic request/response & ResumeData validation
   ├── services/ -> pdf_extractor, groq_client, resume_parser, ats_scorer, ats_advisor,
   │                job_matcher, job_match_advisor, chat_service, session_store (RAM)
   └── utils/    -> file_validation, prompt_safety, logging_config
          │
          ├── PyMuPDF (in-memory PDF text extraction)
          └── Groq API (structured parsing, qualitative insights, grounded chat)
```

### Local Development & Docker Compose (HTTP)

```text
Local Dev:  Browser (http://localhost:5173) ──HTTP──▶ FastAPI (http://127.0.0.1:8000)
Docker:     Browser (http://localhost:3000) ──HTTP──▶ Nginx (:8080) ──/api/*──▶ backend:8000
```

### End-to-End Request Flow

1. **Upload & Parse:** Client posts a PDF to `POST /api/resume/upload` → backend validates file metadata, size, `%PDF-` header, page count, and character ceiling → extracts text in RAM → calls Groq to populate `ResumeData` → creates a UUID4 session in RAM and returns structured JSON.
2. **Analyze & Match:** Dashboard requests `POST /api/resume/{session_id}/ats` or `POST /api/resume/{session_id}/match` → deterministic Python engine computes category scores → Groq optionally adds qualitative commentary → result is cached on the session.
3. **Chat & Reset:** Chat requests `POST /api/chat` → backend verifies active session, updates bounded server-side history, and queries Groq with delimited resume context → `DELETE /api/resume/{session_id}` (or TTL expiration) clears all session data from memory.

---

## Project Structure

```text
ResuMate/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── .github/
│   └── workflows/
│       └── ci.yml                 # Parallel backend & frontend CI workflow
├── backend/
│   ├── .dockerignore
│   ├── .env.example
│   ├── .python-version            # Python 3.12
│   ├── Dockerfile                 # Multi-stage non-root production image (--workers 1)
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── app/
│   │   ├── config.py              # Typed Pydantic Settings & production CORS check
│   │   ├── main.py                # Middleware, exception handlers, router registration
│   │   ├── routes/                # health.py, resume.py, ats.py, job_match.py, chat.py
│   │   ├── schemas/               # common.py, resume.py, ats.py, job_match.py, chat.py
│   │   ├── services/              # pdf_extractor, groq_client, resume_parser, ats_*,
│   │   │                          # job_match*, chat_service, session_store
│   │   └── utils/                 # file_validation.py, logging_config.py, prompt_safety.py
│   └── tests/                     # 69 mocked offline tests across 7 test suites
│       ├── test_ats.py
│       ├── test_chat_and_sessions.py
│       ├── test_health.py
│       ├── test_job_match.py
│       ├── test_resume_parser.py
│       ├── test_security.py
│       └── test_upload.py
└── frontend/
    ├── .dockerignore
    ├── .env.example
    ├── Dockerfile                 # Node 22 Vite builder -> unprivileged Nginx runtime
    ├── eslint.config.js
    ├── index.html
    ├── nginx.conf                 # SPA routing, /api/* reverse proxy, security headers
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    ├── public/
    │   └── favicon.svg
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── components/            # Layout, Navbar, PdfUploadCard, ConfirmResetModal,
        │                          # Icons, chat/*, dashboard/*
        ├── context/               # ResumeSessionContext.jsx
        ├── hooks/                 # useDocumentTitle.js
        ├── pages/                 # LandingPage, DashboardPage, ChatPage, NotFoundPage
        ├── services/              # api.js (Fetch client using VITE_API_URL)
        └── styles/                # reset.css, tokens.css, layout.css
```

---

## Live Deployment

* **Frontend (Vercel):** [https://resumate-beige-chi.vercel.app](https://resumate-beige-chi.vercel.app)
* **Backend Health Endpoint (Render):** [https://resumate-backend-2hwo.onrender.com/api/health](https://resumate-backend-2hwo.onrender.com/api/health)

### Production Configuration Notes

* **Backend (Render):** Deployed over HTTPS with `--workers 1` (required for in-memory sessions), `APP_ENV=production`, `GROQ_API_KEY` stored as a platform secret, and `CORS_ORIGINS` set explicitly to `https://resumate-beige-chi.vercel.app` (without `*` or a trailing slash).
* **Frontend (Vercel):** Built as a static Vite SPA over HTTPS with `VITE_API_URL=https://resumate-backend-2hwo.onrender.com` (public build-time variable, without a trailing slash).

---

## Local Development Setup

### Prerequisites

* **Python 3.12** and **[uv](https://docs.astral.sh/uv/)**
* **Node.js 22+** and **npm**
* **Groq API Key** from [GroqCloud Console](https://console.groq.com/keys)
* **Docker & Docker Compose** *(optional, for containerized execution)*

### 1. Clone the Repository

```bash
git clone https://github.com/Opaque44/resumate.git
cd resumate
```

### 2. Backend Setup (`backend/`)

**macOS / Linux (bash):**

```bash
cd backend
cp .env.example .env
# Edit backend/.env and set GROQ_API_KEY
uv sync --locked
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Windows (PowerShell):**

```powershell
cd backend
Copy-Item .env.example .env
# Edit backend\.env and set GROQ_API_KEY
uv sync --locked
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify the backend is running at `http://127.0.0.1:8000/api/health`.

### 3. Frontend Setup (`frontend/`)

Open a second terminal from the project root:

**macOS / Linux (bash):**

```bash
cd frontend
cp .env.example .env
npm ci
npm run dev
```

**Windows (PowerShell):**

```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
```

Open `http://localhost:5173` in your browser. Local development runs over HTTP; production deployments use HTTPS.

---

## Docker Setup

Docker Compose runs the non-root FastAPI backend (`resumate-backend`, single worker) and unprivileged Nginx frontend (`resumate-frontend` on port `3000`, building with `VITE_API_URL=/` and proxying `/api/*` to `backend:8000`).

Ensure `backend/.env` contains your `GROQ_API_KEY` (loaded at runtime only and excluded by `.dockerignore`). From the project root:

```bash
# Build images and start containers (waits for health checks)
docker-compose up -d --build --wait

# Inspect status and logs
docker-compose ps
docker-compose logs -f backend
docker-compose logs -f frontend

# Stop and remove containers & bridge network
docker-compose down
```

Open `http://localhost:3000` in your browser (local Docker Compose uses HTTP).

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Environment mode (`production` rejects wildcard `*` in `CORS_ORIGINS`). |
| `LOG_LEVEL` | `INFO` | Application logging verbosity. |
| `GROQ_API_KEY` | *(required)* | Groq API secret key (stored in Pydantic `SecretStr`, never exposed to clients). |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model identifier (verify supported models at `console.groq.com/docs/models`). |
| `GROQ_TIMEOUT_SECONDS` | `30` | Timeout per Groq API request in seconds (`> 0`, `<= 120`). |
| `GROQ_MAX_TOKENS_PARSE` | `2048` | Max completion tokens for structured resume parsing. |
| `GROQ_MAX_TOKENS_CHAT` | `1024` | Max completion tokens for chatbot answers. |
| `GROQ_MAX_TOKENS_ATS` | `1024` | Max completion tokens for ATS qualitative feedback. |
| `GROQ_MAX_TOKENS_MATCH` | `1024` | Max completion tokens for job-match qualitative insights. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` *(templates also include `:3000`)* | Allowed frontend origins (comma-separated string or JSON list). |
| `MAX_UPLOAD_SIZE_MB` | `5` | Maximum uploaded PDF size in MB. |
| `MAX_PDF_PAGES` | `20` | Maximum allowed pages per PDF. |
| `MAX_EXTRACTED_CHARS` | `100000` | Maximum extracted text length in characters. |
| `MAX_JSON_BODY_KB` | `128` | Maximum body size for non-multipart JSON requests. |
| `SESSION_TTL_MINUTES` | `30` | Sliding session inactivity expiration in minutes. |
| `MAX_SESSIONS` | `100` | Maximum concurrent active sessions in RAM. |
| `MAX_CHAT_HISTORY` | `20` | Maximum chat turns retained per session. |
| `MAX_QUESTION_CHARS` | `1000` | Maximum chat question length in characters. |
| `MAX_JOB_DESCRIPTION_CHARS` | `15000` | Maximum pasted job description length in characters. |

### Frontend (`frontend/.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VITE_API_URL` | `http://localhost:8000` | Public backend base URL. Use `/` for Docker Nginx same-origin proxying or your Render HTTPS URL for Vercel production builds. Never put secrets in `VITE_*` variables. |

---

## API Documentation

### Endpoints Summary

| Method & Path | Purpose | Request Inputs | Success Response (`200 OK`) |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | Service health status | — | `status`, `service`, `environment` |
| `POST /api/resume/upload` | Validate PDF, extract text, parse via Groq, create session | `multipart/form-data` (`file`: `.pdf`) | `success`, `session_id`, `filename`, `extracted_text`, `page_count`, `character_count`, `structured_resume` |
| `POST /api/resume/{session_id}/ats` | Deterministic ATS score + optional Groq feedback | Path `session_id` (UUID4); optional query `refresh` (`bool`, default `false`) | `session_id`, `label`, `disclaimer`, `overall_score`, `score_band`, `objective_analysis`, `ai_feedback`, `ai_feedback_status`, `ai_feedback_notice` |
| `POST /api/resume/{session_id}/match` | Compare session resume against a job description | Path `session_id` (UUID4); optional query `refresh` (`bool`, default `false`); JSON body (`job_description` min 20 chars) | `session_id`, `job_title`, `company_name`, `label`, `score_explanation`, `overall_score`, `match_band`, `category_scores`, `skills_comparison`, `experience_comparison`, `education_comparison`, `keyword_analysis`, `objective_suggestions`, `ai_insights`, `ai_status`, `ai_notice`, `cached` |
| `POST /api/chat` | Resume-grounded Q&A using session history | JSON `{ "session_id", "question" }` (non-empty after trim) | `session_id`, `answer` |
| `DELETE /api/resume/{session_id}` | Delete session, parsed resume, caches, and history | Path `session_id` (UUID4) | `success`, `session_id`, `message` |

### Example Requests & Responses

#### 1. Health Check (`GET /api/health`)

```bash
curl -s https://resumate-backend-2hwo.onrender.com/api/health
```

```json
{
  "status": "ok",
  "service": "ResuMate API",
  "environment": "production"
}
```

#### 2. Upload & Parse Resume (`POST /api/resume/upload`)

```bash
curl -s -X POST http://127.0.0.1:8000/api/resume/upload \
  -F "file=@resume.pdf;type=application/pdf"
```

```json
{
  "success": true,
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "resume.pdf",
  "extracted_text": "...",
  "page_count": 1,
  "character_count": 1842,
  "structured_resume": {
    "personal_info": {
      "name": "Jane Doe",
      "email": "jane@example.com",
      "phone": null,
      "location": null,
      "professional_summary": "..."
    },
    "skills": {
      "general_skills": ["Problem Solving"],
      "programming_languages": ["Python"],
      "frameworks_and_tools": ["FastAPI", "React"]
    },
    "education": [],
    "work_experience": [],
    "projects": [],
    "certifications": []
  }
}
```

#### 3. ATS Compatibility Analysis (`POST /api/resume/{session_id}/ats`)

```bash
curl -s -X POST "http://127.0.0.1:8000/api/resume/550e8400-e29b-41d4-a716-446655440000/ats"
```

Pass `?refresh=true` to recompute instead of returning the session cache.

#### 4. Job Description Matching (`POST /api/resume/{session_id}/match`)

```bash
curl -s -X POST "http://127.0.0.1:8000/api/resume/550e8400-e29b-41d4-a716-446655440000/match" \
  -H "Content-Type: application/json" \
  -d '{
    "job_title": "Backend Engineer",
    "company_name": "Example Corp",
    "job_description": "Required: Python, FastAPI, PostgreSQL, REST APIs. Preferred: Docker."
  }'
```

#### 5. Resume-Grounded Chat (`POST /api/chat`)

```bash
curl -s -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "550e8400-e29b-41d4-a716-446655440000",
    "question": "Which backend frameworks are listed on this resume?"
  }'
```

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "answer": "Based on the uploaded resume, FastAPI is listed under frameworks and tools."
}
```

#### 6. Delete Session (`DELETE /api/resume/{session_id}`)

```bash
curl -s -X DELETE http://127.0.0.1:8000/api/resume/550e8400-e29b-41d4-a716-446655440000
```

```json
{
  "success": true,
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Resume session and conversation history deleted."
}
```

#### Standard Error Response (`ErrorResponse`)

All HTTP, validation (`422`), payload-size (`413`), missing-session (`404`), upstream Groq rate-limit (`429`; not an implemented per-IP rate limiter), and upstream provider (`502` / `503` / `504`) errors return a consistent JSON schema without stack traces, raw user input, or credentials:

```json
{
  "detail": "Resume session was not found or has expired. Please upload your resume again.",
  "error_code": "http_404"
}
```

---

## CI/CD & Testing

### GitHub Actions CI ([.github/workflows/ci.yml](.github/workflows/ci.yml))

Triggered automatically on `push` and `pull_request` events targeting `main` with least-privilege `permissions: contents: read` and `persist-credentials: false`. Two independent jobs run in parallel on `ubuntu-latest`:

* **`backend` (`Backend Checks`):** Sets up Python 3.12 via `astral-sh/setup-uv` with `uv.lock` caching, then runs `uv sync --locked`, `uv run ruff check .`, and `uv run pytest -v` (69 offline tests using mocked Groq SDK calls—no API key required).
* **`frontend` (`Frontend Checks`):** Sets up Node.js 22 via `actions/setup-node` with `package-lock.json` caching, then runs `npm ci`, `npm run lint`, and `npm run build`.

### Running Checks & Dependency Audits Locally

**Backend (`backend/`):**

```bash
uv run ruff check .
uv run pytest -v
```

For `pip-audit`, export to a temporary file outside the repository so generated files cannot be committed accidentally:

```bash
# macOS / Linux (bash)
uv export --no-hashes -o /tmp/resumate-reqs.txt
uvx pip-audit -r /tmp/resumate-reqs.txt
rm -f /tmp/resumate-reqs.txt
```

```powershell
# Windows (PowerShell)
uv export --no-hashes -o "$env:TEMP\resumate-reqs.txt"
uvx pip-audit -r "$env:TEMP\resumate-reqs.txt"
Remove-Item -Force "$env:TEMP\resumate-reqs.txt"
```

**Frontend (`frontend/`):**

```bash
npm run lint
npm run build
npm audit
```

---

## Security Controls & Known Limitations

### Implemented Security Controls

* **PDF & Payload Validation:** Enforces `.pdf` extension, MIME type, streaming file size ceiling (`MAX_UPLOAD_SIZE_MB`), `%PDF-` signature check, page limit (`MAX_PDF_PAGES=20` before extraction), extracted text cap (`MAX_EXTRACTED_CHARS=100000`), filename sanitization, and a `128 KB` streaming body limit (`HTTP 413`) on non-multipart JSON endpoints ([JsonBodySizeLimitMiddleware](backend/app/main.py)).
* **Session & Log Privacy:** Session lookups validate UUID4 format before indexing, return generic `404` responses, redact session IDs from logged request paths, mask `GROQ_API_KEY` via `SecretStr`, and never log extracted resume text, job descriptions, or chat payloads.
* **Prompt Injection Mitigation:** Resume text, questions, and job descriptions are stripped of colliding boundary tags and wrapped inside explicit delimiter tags before sending prompts to Groq.
* **HTTP & CORS Hardening:** Attaches `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Cache-Control: no-store` on `/api/*` responses; `APP_ENV=production` rejects wildcard `*` in `CORS_ORIGINS`.
* **Container Hardening:** Backend runs as non-root `appuser` (`python:3.12-slim`) and frontend runs as non-root `nginxinc/nginx-unprivileged:alpine`.

### Privacy Disclosure & Known Limitations

* **External AI Processing:** Although ResuMate does not store uploaded PDFs on disk or persist data in a database, extracted resume text, pasted job descriptions, and relevant conversation/analysis context are transmitted to the configured Groq API for parsing, qualitative insights, and chat responses.
* **Ephemeral RAM Sessions & Render Cold Starts:** Active sessions live only in server RAM under `--workers 1`. Backend restarts, redeploys, inactivity beyond `SESSION_TTL_MINUTES`, or Render free-tier idle spin-downs clear all active sessions.
* **Estimated Scores Only:** Both ATS Compatibility and Job Description Match scores are rule-based guidance metrics, not guarantees of real-world ATS parsing or hiring outcomes.
* **MVP Boundaries:** No user authentication, persistent database, OCR for scanned image-only PDFs, or per-IP HTTP rate limiting is included in this MVP.
