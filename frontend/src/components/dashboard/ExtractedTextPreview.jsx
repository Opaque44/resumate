import { useState } from "react";
import { FileTextIcon } from "../Icons";

export default function ExtractedTextPreview({ extractedText }) {
  const [isExpanded, setIsExpanded] = useState(false);

  if (!extractedText) {
    return null;
  }

  return (
    <section className="card dashboard-section">
      <div className="extracted-header">
        <div className="section-header" style={{ marginBottom: 0 }}>
          <span className="section-icon" aria-hidden="true">
            <FileTextIcon size={18} />
          </span>
          <div>
            <h2 className="section-title">Raw Extracted PDF Text</h2>
            <p className="section-subtitle">
              Inspect the exact text extracted by PyMuPDF before AI structuring
            </p>
          </div>
        </div>

        <button
          type="button"
          className="btn btn-secondary btn-sm"
          aria-expanded={isExpanded}
          onClick={() => setIsExpanded((prev) => !prev)}
        >
          {isExpanded ? "Hide Text" : "Show Extracted Text"}
        </button>
      </div>

      {isExpanded && (
        <pre className="extracted-text-box">{extractedText}</pre>
      )}
    </section>
  );
}
