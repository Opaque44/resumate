import { Link } from "react-router-dom";
import {
  CheckCircleIcon,
  MessageSquareIcon,
  TrashIcon,
} from "../components/Icons";
import PdfUploadCard from "../components/PdfUploadCard";
import { useResumeSession } from "../context/ResumeSessionContext";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export default function LandingPage() {
  useDocumentTitle("Home");
  const {
    hasActiveSession,
    uploadMeta,
    sessionNotice,
    setSessionNotice,
    openResetModal,
  } = useResumeSession();

  return (
    <div className="stack-lg">
      {sessionNotice && (
        <div className="alert alert-success" role="status">
          <CheckCircleIcon size={18} />
          <span style={{ flex: 1 }}>{sessionNotice}</span>
          <button
            type="button"
            className="alert-dismiss"
            onClick={() => setSessionNotice(null)}
            aria-label="Dismiss notification"
          >
            Dismiss
          </button>
        </div>
      )}

      {hasActiveSession && (
        <div className="active-session-banner">
          <div>
            <p className="active-session-title">
              Active resume session: <strong>{uploadMeta?.filename}</strong>
            </p>
            <p className="active-session-subtitle">
              You can return to your structured dashboard, continue chatting, or
              upload a new PDF below to start a fresh session.
            </p>
          </div>
          <div className="active-session-actions">
            <Link to="/dashboard" className="btn btn-primary btn-sm">
              Open Dashboard
            </Link>
            <Link to="/chat" className="btn btn-secondary btn-sm">
              <MessageSquareIcon size={15} />
              <span>Open Chat</span>
            </Link>
            <button
              type="button"
              className="btn btn-ghost-danger btn-sm"
              onClick={openResetModal}
            >
              <TrashIcon size={15} />
              <span>Reset</span>
            </button>
          </div>
        </div>
      )}

      <section className="card">
        <div className="page-header">
          <span className="badge">AI-Powered Resume Assistant</span>
          <h1 className="page-title" style={{ marginTop: "0.75rem" }}>
            Understand and chat with your resume in seconds
          </h1>
          <p className="page-subtitle">
            Upload a PDF resume to extract structured details into an organized
            dashboard, then ask questions answered strictly from your resume.
          </p>
        </div>

        <PdfUploadCard />
      </section>

      <section className="grid-cards" aria-label="How ResuMate works">
        <article className="card feature-card">
          <span className="feature-step">1</span>
          <h2>Upload Your PDF</h2>
          <p>
            PDFs are validated and processed in server memory only—never saved
            permanently to disk.
          </p>
        </article>
        <article className="card feature-card">
          <span className="feature-step">2</span>
          <h2>Review Structured Data</h2>
          <p>
            Inspect personal details, skills, experience, projects, education,
            and certifications in a clean dashboard.
          </p>
        </article>
        <article className="card feature-card">
          <span className="feature-step">3</span>
          <h2>Ask Honest Questions</h2>
          <p>
            Chat with an AI grounded strictly in your resume—if something is
            missing, it tells you honestly.
          </p>
        </article>
      </section>
    </div>
  );
}
