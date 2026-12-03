import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useResumeSession } from "../context/ResumeSessionContext";
import { uploadResume } from "../services/api";
import {
  AlertCircleIcon,
  FileTextIcon,
  UploadIcon,
} from "./Icons";

const MAX_CLIENT_UPLOAD_MB = 5;
const MAX_CLIENT_UPLOAD_BYTES = MAX_CLIENT_UPLOAD_MB * 1024 * 1024;

function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function isPdfCandidate(file) {
  if (!file) return false;
  const hasPdfExtension = file.name.toLowerCase().endsWith(".pdf");
  const hasPdfMime =
    !file.type ||
    file.type === "application/pdf" ||
    file.type === "application/x-pdf";
  return hasPdfExtension && hasPdfMime;
}

export default function PdfUploadCard() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);
  const { setUploadedSession } = useResumeSession();

  const [selectedFile, setSelectedFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  const handleFileSelection = (file) => {
    if (!file || isUploading) return;
    setErrorMessage(null);

    if (!isPdfCandidate(file)) {
      setSelectedFile(null);
      setErrorMessage("Please select a valid PDF (.pdf) file.");
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setErrorMessage("The selected PDF file is empty (0 bytes).");
      return;
    }

    if (file.size > MAX_CLIENT_UPLOAD_BYTES) {
      setSelectedFile(null);
      setErrorMessage(
        `File exceeds the ${MAX_CLIENT_UPLOAD_MB} MB upload limit.`
      );
      return;
    }

    setSelectedFile(file);
  };

  const handleInputChange = (event) => {
    const file = event.target.files?.[0];
    handleFileSelection(file);
    // Reset input value so re-selecting the same file still triggers onChange.
    event.target.value = "";
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    if (!isUploading) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (event) => {
    event.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading) return;

    const droppedFile = event.dataTransfer.files?.[0];
    handleFileSelection(droppedFile);
  };

  const handleUploadSubmit = async () => {
    if (!selectedFile || isUploading) return;

    setIsUploading(true);
    setErrorMessage(null);

    try {
      const result = await uploadResume(selectedFile);
      setUploadedSession(result);
      navigate("/dashboard");
    } catch (error) {
      setErrorMessage(
        error.message || "Unable to upload and analyze this PDF resume."
      );
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="upload-wrapper">
      <div
        className={`dropzone ${isDragging ? "dropzone-active" : ""} ${
          isUploading ? "dropzone-disabled" : ""
        }`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <input
          ref={fileInputRef}
          id="resume-file-input"
          type="file"
          accept=".pdf,application/pdf"
          className="sr-only"
          onChange={handleInputChange}
          disabled={isUploading}
        />

        <div className="dropzone-icon" aria-hidden="true">
          <UploadIcon size={28} />
        </div>

        <h2 className="dropzone-title">
          {isDragging ? "Drop your PDF resume here" : "Upload your resume PDF"}
        </h2>
        <p className="dropzone-subtitle">
          Drag and drop your PDF file here, or browse from your computer.
        </p>

        <div className="dropzone-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => fileInputRef.current?.click()}
            disabled={isUploading}
          >
            Browse PDF
          </button>
        </div>

        <p className="dropzone-hint">PDF files only · Processed in memory</p>
      </div>

      {selectedFile && (
        <div className="selected-file-bar">
          <div className="selected-file-info">
            <span className="selected-file-icon" aria-hidden="true">
              <FileTextIcon size={18} />
            </span>
            <div>
              <p className="selected-file-name">{selectedFile.name}</p>
              <p className="selected-file-size">
                {formatFileSize(selectedFile.size)}
              </p>
            </div>
          </div>

          <div className="selected-file-actions">
            {!isUploading && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setSelectedFile(null);
                  setErrorMessage(null);
                }}
              >
                Remove
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleUploadSubmit}
              disabled={isUploading}
            >
              {isUploading ? "Analyzing Resume..." : "Analyze Resume"}
            </button>
          </div>
        </div>
      )}

      {isUploading && (
        <div className="upload-progress-box" role="status" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          <div>
            <p className="upload-progress-title">
              Extracting text &amp; structuring your resume...
            </p>
            <p className="upload-progress-subtitle">
              This usually takes a few seconds. Please wait without refreshing.
            </p>
          </div>
        </div>
      )}

      {errorMessage && (
        <div className="alert alert-error" role="alert" style={{ marginTop: "1rem" }}>
          <AlertCircleIcon size={18} />
          <span>{errorMessage}</span>
        </div>
      )}
    </div>
  );
}
