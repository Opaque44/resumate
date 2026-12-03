# ResuMate — AI-Powered Resume Assistant

ResuMate is a full-stack web application that helps students and job seekers inspect how their PDF resume parses, evaluate general resume quality with a deterministic **ATS Compatibility Score**, compare their resume against a specific **Job Description**, and ask grounded questions through an **AI Resume Chatbot**—without inventing qualifications or permanently storing uploaded resumes.

---

## Problem Statement

Job seekers often struggle to understand how automated resume parsers read their PDFs, which sections are weak or missing, how closely their resume aligns with a specific job posting, and where AI tools invent details instead of sticking to what is actually written. ResuMate addresses this by combining in-memory PDF extraction, Pydantic-validated structured parsing, transparent rule-based scoring, and strictly grounded AI feedback.

---

## Features

* **PDF Resume Upload & Validation:** Drag-and-drop or browse PDF uploads validated by extension, MIME type, streaming file size (`MAX_UPLOAD_SIZE_MB`), `%PDF-` magic signature, page count (`MAX_PDF_PAGES`), and extracted character limits (`MAX_EXTRACTED_CHARS`), processed strictly in memory via PyMuPDF.
* **Structured Resume Dashboard:** Displays personal information, professional summary, categorized skills (programming languages, frameworks/tools, general skills), work experience, projects, education, certifications, and an optional raw extracted text viewer. Missing fields appear honestly as empty/not provided.
* **ATS Compatibility Score Analyzer:** Computes a deterministic `0–100` score in Python across 8 measurable categories (contact info, summary, section completeness, skills, experience/projects, education/certifications, formatting/extraction quality, and measurable achievements/action language) with expandable breakdowns and optional Groq qualitative feedback. Projects count fairly as practical experience for freshers, and optional certifications never penalize complete education sections.
* **Job Description Matching:** Compares the active resume session against a pasted job description (with optional job title and company name) using deterministic weighting:
  * **Skills Alignment (45 pts):** Distinguishes required (`2x` weight) vs. preferred (`1x` weight) skills, uses conservative partial matching (e.g., `SQL` ↔ `PostgreSQL`), and prevents false positives such as `Java` ↔ `JavaScript` or `Docker` ↔ `Kubernetes`.
  * **Experience Comparison (25 pts):** Separates professional roles from internships/projects, merges overlapping employment date intervals, and avoids penalties when a posting does not specify experience.
  * **Education Comparison (15 pts):** Recognizes equivalent and higher qualifications (e.g., `M.Tech` satisfies `Bachelor's`) and avoids penalties when unspecified.
  * **JD Keyword Coverage (15 pts):** Measures additional role and responsibility terminology while excluding skills already scored in Skills Alignment.
* **Resume-Grounded AI Chatbot:** Maintains per-session conversation history on the backend (bounded by `MAX_CHAT_HISTORY`), treats resume text and user questions as untrusted data inside boundary tags, and responds honestly when information is missing from the resume.
* **In-Memory Session Lifecycle & Reset:** Each upload creates a UUID4 session with sliding TTL expiration (`SESSION_TTL_MINUTES`), capacity limits (`MAX_SESSIONS`), and explicit reset/deletion (`DELETE /api/resume/{session_id}`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, Vite 6, React Router 7, JavaScript, CSS |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings |
| **AI Integration** | Groq Python SDK (`groq`), Groq API (`GROQ_MODEL` configurable via env) |
| **PDF Processing** | PyMuPDF (`pymupdf`) |
| **Package Management** | `uv` (Python), `npm` (Frontend) |
| **Quality & Security** | `pytest`, `httpx`, `ruff`, `pip-audit`, `eslint`, `npm audit` |
| **Containers** | Docker, Docker Compose, Nginx (`nginxinc/nginx-unprivileged:alpine`) |

---

## Architecture Diagram

```text
Browser (http://localhost:5173 in dev  |  http://localhost:3000 in Docker; HTTP locally, HTTPS in production)
   │
   ▼
[React + Vite Frontend]  ──(Docker: Nginx serves SPA & proxies /api/*)──┐
   │                                                                     │
   │ HTTP (local dev) / HTTPS (production) JSON & multipart/form-data    │
   ▼                                                                     ▼
[FastAPI + Uvicorn Backend (single worker: --workers 1)]
   ├── Middleware: JSON Body Limit (128 KB), Security Headers, CORS
   ├── routes/     -> health, resume (upload/delete), ats, job_match, chat
   ├── schemas/    -> Pydantic request/response & ResumeData validation
   ├── services/   -> pdf_extractor, groq_client, resume_parser, ats_scorer,
   │                  ats_advisor, job_matcher, job_match_advisor,
   │                  chat_service, session_store (in-memory RAM)
   └── utils/      -> file_validation, prompt_safety, logging_config
          │
          ├── PyMuPDF (in-memory PDF text extraction)
          └── Groq API (structured parsing, qualitative notes, grounded chat)
```

---

## Project Folder Structure

```text
ResuMate/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── backend/
│   ├── .dockerignore
│   ├── .env.example
│   ├── .python-version
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── app/
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── routes/          # health.py, resume.py, ats.py, job_match.py, chat.py
│   │   ├── schemas/         # common.py, resume.py, ats.py, job_match.py, chat.py
│   │   ├── services/        # pdf_extractor, groq_client, resume_parser, ats_*, job_match*, chat_service, session_store
│   │   └── utils/           # file_validation.py, logging_config.py, prompt_safety.py
│   └── tests/               # test_health, test_upload, test_resume_parser, test_chat_and_sessions, test_ats, test_job_match, test_security
└── frontend/
    ├── .dockerignore
    ├── .env.example
    ├── Dockerfile
    ├── eslint.config.js
    ├── index.html
    ├── nginx.conf
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    ├── public/
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── components/      # Layout, Navbar, PdfUploadCard, ConfirmResetModal, chat/*, dashboard/*
        ├── context/         # ResumeSessionContext.jsx
        ├── hooks/           # useDocumentTitle.js
        ├── pages/           # LandingPage, DashboardPage, ChatPage, NotFoundPage
        ├── services/        # api.js
        └── styles/          # reset.css, tokens.css, layout.css
```

---

## Prerequisites

* **Python 3.12** and **[uv](https://docs.astral.sh/uv/)** (for local backend development)
* **Node.js 22+** and **npm** (for local frontend development)
* **Docker & Docker Compose** (optional, for containerized execution)
* **Groq API Key** (free account at [GroqCloud Console](https://console.groq.com/keys))

---

## Local Development Setup

### 1. Configure Backend

```powershell
cd backend
Copy-Item .env.example .env
```

Edit `backend/.env` and set your `GROQ_API_KEY` (never commit `backend/.env`). Check [Groq Supported Models](https://console.groq.com/docs/models) if you want to change `GROQ_MODEL`.

Install dependencies and start the backend server (using a single worker for in-memory sessions):

```powershell
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend health check: `http://127.0.0.1:8000/api/health`

### 2. Configure Frontend

In a second terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173` in your browser (local development uses HTTP; production deployment is expected to use HTTPS).

---

## Docker Setup & Commands

Docker Compose runs the FastAPI backend (`resumate-backend`, single worker, non-root `appuser`) and the Nginx-served React frontend (`resumate-frontend`, non-root `nginx` on port `3000`). Nginx serves the static SPA and reverse-proxies `/api/*` over the internal Docker network to `backend:8000`.

Ensure `backend/.env` exists with your `GROQ_API_KEY` (it is mounted only at runtime and excluded by `.dockerignore` from image layers).

From the project root (`ResuMate/`):

```powershell
# Build images and start containers (waits for health checks)
docker-compose up -d --build --wait

# Check container status and health
docker-compose ps

# View container logs
docker-compose logs -f backend
docker-compose logs -f frontend

# Rebuild after code changes
docker-compose up -d --build

# Stop and remove containers & network
docker-compose down
```

Open `http://localhost:3000` in your browser (local Docker Compose uses HTTP; production deployment should sit behind HTTPS).

---

## Environment Variable Configuration

### Backend (`backend/.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | Environment label (`production` disallows `*` in `CORS_ORIGINS`). |
| `LOG_LEVEL` | `INFO` | Console logging level. |
| `GROQ_API_KEY` | *(required)* | Secret Groq API key (loaded into `SecretStr`, never exposed to frontend). |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Configurable Groq model ID (verify current support at `console.groq.com/docs/models`). |
| `GROQ_TIMEOUT_SECONDS` | `30` | Timeout per Groq API call in seconds. |
| `GROQ_MAX_TOKENS_PARSE` | `2048` | Max completion tokens for structured resume parsing. |
| `GROQ_MAX_TOKENS_CHAT` | `1024` | Max completion tokens for chat answers. |
| `GROQ_MAX_TOKENS_ATS` | `1024` | Max completion tokens for ATS qualitative feedback. |
| `GROQ_MAX_TOKENS_MATCH` | `1024` | Max completion tokens for job match qualitative insights. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` (`.env.example` also includes `:3000`) | Allowed frontend origins (comma-separated string or JSON list). |
| `MAX_UPLOAD_SIZE_MB` | `5` | Maximum PDF file upload size in MB. |
| `MAX_PDF_PAGES` | `20` | Maximum allowed pages per uploaded PDF. |
| `MAX_EXTRACTED_CHARS` | `100000` | Maximum extracted character ceiling per PDF. |
| `MAX_JSON_BODY_KB` | `128` | Maximum request body size for non-multipart JSON endpoints. |
| `SESSION_TTL_MINUTES` | `30` | Sliding session inactivity timeout in minutes. |
| `MAX_SESSIONS` | `100` | Maximum concurrent active in-memory sessions. |
| `MAX_CHAT_HISTORY` | `20` | Maximum stored chat turns retained per session. |
| `MAX_QUESTION_CHARS` | `1000` | Maximum chat question length in characters. |
| `MAX_JOB_DESCRIPTION_CHARS` | `15000` | Maximum pasted job description length in characters. |

### Frontend (`frontend/.env`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VITE_API_URL` | `http://localhost:8000` | Public backend base URL. Set to `/` during Docker Nginx builds for same-origin `/api/*` proxying. Never place secrets in `VITE_*` variables. |

---

## API Endpoints

| Method & Path | Purpose | Request | Success Response (`200 OK`) |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | Service health status (no secrets exposed) | — | `{ "status": "ok", "service": "ResuMate API", "environment": "..." }` |
| `POST /api/resume/upload` | Validate PDF, extract text, parse via Groq, create session | `multipart/form-data` (`file`: `.pdf`) | `success`, `session_id`, `filename`, `extracted_text`, `page_count`, `character_count`, `structured_resume` |
| `POST /api/resume/{session_id}/ats` | Run deterministic ATS Compatibility Score + optional Groq review (`?refresh=true` bypasses cache) | Path `session_id` (UUID4), optional query `refresh` (`bool`, default `false`) | `session_id`, `label`, `disclaimer`, `overall_score`, `score_band`, `objective_analysis`, `ai_feedback`, `ai_feedback_status`, `ai_feedback_notice` |
| `POST /api/resume/{session_id}/match` | Compare active resume against a job description (`?refresh=true` bypasses cache) | Path `session_id` (UUID4), optional query `refresh` (`bool`, default `false`), JSON: `{ "job_title"?, "company_name"?, "job_description" }` (`job_description` min 20 chars, max `MAX_JOB_DESCRIPTION_CHARS`) | `session_id`, `job_title`, `company_name`, `label`, `score_explanation`, `overall_score`, `match_band`, `category_scores`, `skills_comparison`, `experience_comparison`, `education_comparison`, `keyword_analysis`, `objective_suggestions`, `ai_insights`, `ai_status`, `ai_notice`, `cached` |
| `POST /api/chat` | Ask a question grounded in the session's uploaded resume | JSON: `{ "session_id", "question" }` (`question` max `MAX_QUESTION_CHARS`) | `{ "session_id", "answer" }` |
| `DELETE /api/resume/{session_id}` | Delete active session, resume data, caches, and chat history | Path `session_id` (UUID4) | `{ "success": true, "session_id": "...", "message": "..." }` |

Error responses (e.g., `400`, `404`, `413`, `422`, `502`, `503`) return JSON with a `detail` message without exposing stack traces, untrusted session IDs, or API credentials.

---

## Testing, Linting & Security Audits

All backend automated tests mock Groq SDK calls so they run offline without consuming API quota.

```powershell
# Backend tests, linting, and dependency audit (from backend/)
uv run pytest -v
uv run ruff check .
uv export --no-hashes -o reqs.txt
uvx pip-audit -r reqs.txt

# Frontend linting, build, and dependency audit (from frontend/)
npm run lint
npm run build
npm audit
```

---

## Security Considerations & Known Limitations

* **Ephemeral In-Memory Sessions:** Uploaded resumes, parsed JSON, chat history, ATS results, and job-match caches are stored strictly in server RAM. **All active sessions disappear when the backend restarts, redeploys, or exceeds `SESSION_TTL_MINUTES`.**
* **External AI Processing & Privacy Disclosure:** Even though ResuMate does not permanently store uploaded PDF files or persist resume data in a database, **extracted resume text, pasted job descriptions, and relevant conversation and analysis context are sent to the configured Groq API** for structured parsing, qualitative ATS/job-match commentary, and chatbot answers. Do not upload sensitive documents unless sending text to Groq is acceptable under your privacy requirements.
* **Single-Worker Requirement:** Because session state is in-memory, the backend must run with `--workers 1`. Scaling horizontally would require an external session store.
* **Estimated Scores Only:** Both the **ATS Compatibility Score** and **Job Description Match Score** are transparent guidance estimates computed deterministically from extracted text and structured fields—not guarantees of real-world ATS parsing or hiring outcomes.
* **Untrusted Input Isolation:** Resume text, user chat questions, and job descriptions are wrapped in XML-style boundary delimiters and never logged in application logs.
* **Transport Security (HTTP vs. HTTPS):** Local development (`http://localhost:5173`, `http://127.0.0.1:8000`) and local Docker Compose (`http://localhost:3000`) use plain HTTP for local testing only. Production deployments are expected to enforce **HTTPS** via TLS termination at the hosting platform or reverse proxy.
* **MVP Scope:** No database, user authentication, OCR for scanned image-only PDFs, or per-IP HTTP rate limiting is included in this MVP.

---

## Deployment

**Coming Soon** — Production deployment instructions (with HTTPS) for **Render** (backend), **Vercel** (frontend), and **GitHub Actions CI** will be added in the upcoming deployment phases.
