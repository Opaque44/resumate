import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useResumeSession } from "../context/ResumeSessionContext";
import { AlertCircleIcon, TrashIcon } from "./Icons";

export default function ConfirmResetModal() {
  const navigate = useNavigate();
  const {
    isResetModalOpen,
    isDeletingSession,
    deleteError,
    uploadMeta,
    closeResetModal,
    confirmDeleteSession,
    clearLocalSession,
  } = useResumeSession();

  useEffect(() => {
    if (!isResetModalOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        closeResetModal();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isResetModalOpen, closeResetModal]);

  if (!isResetModalOpen) {
    return null;
  }

  const handleConfirm = async () => {
    const ok = await confirmDeleteSession();
    if (ok) {
      navigate("/");
    }
  };

  const handleForceClear = () => {
    clearLocalSession(
      "Local session cleared. Backend data could not be reached and will expire automatically."
    );
    navigate("/");
  };

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          closeResetModal();
        }
      }}
    >
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="reset-modal-title"
      >
        <div className="modal-header">
          <span className="modal-icon-danger" aria-hidden="true">
            <TrashIcon size={20} />
          </span>
          <div>
            <h2 id="reset-modal-title" className="modal-title">
              Reset resume session?
            </h2>
            <p className="modal-description">
              This will permanently delete{" "}
              <strong>{uploadMeta?.filename || "your uploaded resume"}</strong>{" "}
              and clear all chat history from server memory.
            </p>
          </div>
        </div>

        {deleteError && (
          <div className="alert alert-error" role="alert" style={{ marginTop: "1rem" }}>
            <AlertCircleIcon size={16} />
            <span>{deleteError}</span>
          </div>
        )}

        <div className="modal-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={closeResetModal}
            disabled={isDeletingSession}
          >
            Cancel
          </button>

          {deleteError && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleForceClear}
              disabled={isDeletingSession}
            >
              Clear Locally
            </button>
          )}

          <button
            type="button"
            className="btn btn-danger"
            onClick={handleConfirm}
            disabled={isDeletingSession}
          >
            {isDeletingSession ? "Deleting..." : "Yes, Delete Session"}
          </button>
        </div>
      </div>
    </div>
  );
}
