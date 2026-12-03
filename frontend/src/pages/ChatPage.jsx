import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircleIcon,
  FileTextIcon,
  MessageSquareIcon,
  TrashIcon,
  UploadIcon,
} from "../components/Icons";
import ChatInput from "../components/chat/ChatInput";
import ChatMessageList from "../components/chat/ChatMessageList";
import SuggestedQuestions from "../components/chat/SuggestedQuestions";
import { useResumeSession } from "../context/ResumeSessionContext";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { sendChatMessage } from "../services/api";

export default function ChatPage() {
  useDocumentTitle("AI Chat");
  const navigate = useNavigate();
  const {
    sessionId,
    hasActiveSession,
    uploadMeta,
    chatMessages,
    appendChatMessage,
    clearLocalSession,
    openResetModal,
  } = useResumeSession();

  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState(null);
  const [sessionExpired, setSessionExpired] = useState(false);

  if (!hasActiveSession) {
    return (
      <section className="card empty-page-card">
        <span className="empty-page-icon" aria-hidden="true">
          <MessageSquareIcon size={28} />
        </span>
        <h1 className="page-title">Upload a resume to start chatting</h1>
        <p className="page-subtitle" style={{ marginInline: "auto" }}>
          ResuMate answers questions strictly using your active resume session.
          Upload a PDF resume first to begin.
        </p>
        <div className="button-group" style={{ justifyContent: "center" }}>
          <Link to="/" className="btn btn-primary">
            <UploadIcon size={16} />
            <span>Upload Resume PDF</span>
          </Link>
        </div>
      </section>
    );
  }

  const handleSendQuestion = async (questionText) => {
    const trimmed = questionText.trim();
    if (!trimmed || !sessionId || isSending || sessionExpired) return;

    setChatError(null);
    appendChatMessage({ role: "user", content: trimmed });
    setIsSending(true);

    try {
      const response = await sendChatMessage(sessionId, trimmed);
      appendChatMessage({
        role: "assistant",
        content: response.answer,
      });
    } catch (error) {
      if (error.status === 404) {
        setSessionExpired(true);
        setChatError(
          "This resume session has expired or the backend restarted. Please upload your resume again."
        );
      } else {
        setChatError(
          error.message || "Unable to get a response from the AI assistant."
        );
      }
    } finally {
      setIsSending(false);
    }
  };

  const handleExpiredReset = () => {
    clearLocalSession(
      "Your previous resume session expired. Please upload a PDF to start a new session."
    );
    navigate("/");
  };

  return (
    <div className="stack-lg">
      <section className="card dashboard-toolbar">
        <div>
          <span className="badge">Resume-Grounded AI Chat</span>
          <h1 className="page-title" style={{ marginTop: "0.5rem" }}>
            Ask about {uploadMeta?.filename || "your resume"}
          </h1>
          <p className="toolbar-meta">
            Conversation history is maintained securely on the backend for this
            session.
          </p>
        </div>

        <div className="toolbar-actions">
          <Link to="/dashboard" className="btn btn-secondary">
            <FileTextIcon size={16} />
            <span>View Dashboard</span>
          </Link>
          <button
            type="button"
            className="btn btn-ghost-danger"
            onClick={openResetModal}
          >
            <TrashIcon size={16} />
            <span>Reset Session</span>
          </button>
        </div>
      </section>

      <section className="card chat-container">
        <SuggestedQuestions
          onSelectQuestion={handleSendQuestion}
          disabled={isSending || sessionExpired}
        />

        <ChatMessageList
          messages={chatMessages}
          isLoading={isSending}
          filename={uploadMeta?.filename}
        />

        {chatError && (
          <div className="alert alert-error" role="alert" style={{ marginBottom: "1rem" }}>
            <AlertCircleIcon size={18} />
            <span style={{ flex: 1 }}>{chatError}</span>
            {sessionExpired && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleExpiredReset}
              >
                Upload New Resume
              </button>
            )}
          </div>
        )}

        <ChatInput
          onSend={handleSendQuestion}
          disabled={sessionExpired}
          isSending={isSending}
        />
      </section>
    </div>
  );
}
