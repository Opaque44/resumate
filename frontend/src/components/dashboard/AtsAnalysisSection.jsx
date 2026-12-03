import { useState } from "react";
import {
  AlertCircleIcon,
  BarChartIcon,
  CheckCircleIcon,
  ChevronDownIcon,
  RefreshIcon,
  SparklesIcon,
} from "../Icons";

function bandClassName(scoreBand) {
  if (scoreBand === "Strong") return "ats-band-strong";
  if (scoreBand === "Good") return "ats-band-good";
  return "ats-band-weak";
}

function statusLabel(status) {
  if (status === "strong") return "Strong";
  if (status === "fair") return "Fair";
  return "Needs Work";
}

function ScoreRing({ score, scoreBand }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const strokeDashoffset = circumference * (1 - clamped / 100);

  return (
    <div className="ats-ring-wrapper">
      <svg
        className={`ats-ring ${bandClassName(scoreBand)}`}
        width="132"
        height="132"
        viewBox="0 0 132 132"
        role="img"
        aria-label={`ATS Compatibility Score: ${clamped} out of 100`}
      >
        <circle
          className="ats-ring-track"
          cx="66"
          cy="66"
          r={radius}
          strokeWidth="10"
          fill="none"
        />
        <circle
          className="ats-ring-progress"
          cx="66"
          cy="66"
          r={radius}
          strokeWidth="10"
          fill="none"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          transform="rotate(-90 66 66)"
        />
      </svg>
      <div className="ats-ring-center">
        <span className="ats-ring-score">{clamped}</span>
        <span className="ats-ring-max">/ 100</span>
      </div>
    </div>
  );
}

function FeedbackList({ title, items, emptyText, tone = "neutral" }) {
  return (
    <div className={`ats-feedback-box ats-feedback-${tone}`}>
      <h4 className="ats-feedback-title">{title}</h4>
      {items && items.length > 0 ? (
        <ul className="bullet-list ats-compact-list">
          {items.map((item, idx) => (
            <li key={idx}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="empty-inline">{emptyText}</p>
      )}
    </div>
  );
}

export default function AtsAnalysisSection({
  analysis,
  isLoading,
  error,
  onRetry,
  onRefresh,
}) {
  const [expandedCategories, setExpandedCategories] = useState(() => new Set());

  const categories = analysis?.objective_analysis?.categories || [];
  const allExpanded =
    categories.length > 0 && expandedCategories.size === categories.length;

  const toggleCategory = (id) => {
    setExpandedCategories((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const toggleAll = () => {
    if (allExpanded) {
      setExpandedCategories(new Set());
    } else {
      setExpandedCategories(new Set(categories.map((cat) => cat.id)));
    }
  };

  return (
    <section className="card dashboard-section" aria-labelledby="ats-heading">
      <div className="ats-section-top">
        <div className="section-header" style={{ marginBottom: 0 }}>
          <span className="section-icon" aria-hidden="true">
            <BarChartIcon size={18} />
          </span>
          <div>
            <h2 id="ats-heading" className="section-title">
              {analysis?.label || "ATS Compatibility Score"}
            </h2>
            <p className="section-subtitle">
              Measurable Python-computed checks combined with optional AI qualitative review
            </p>
          </div>
        </div>

        {analysis && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onRefresh}
            disabled={isLoading}
          >
            <RefreshIcon size={14} />
            <span>{isLoading ? "Refreshing..." : "Re-run Analysis"}</span>
          </button>
        )}
      </div>

      {isLoading && !analysis && (
        <div className="upload-progress-box" role="status" aria-live="polite">
          <span className="spinner" aria-hidden="true" />
          <div>
            <p className="upload-progress-title">
              Calculating ATS Compatibility Score...
            </p>
            <p className="upload-progress-subtitle">
              Running measurable section, formatting, and wording checks on your resume.
            </p>
          </div>
        </div>
      )}

      {error && !analysis && (
        <div className="alert alert-error" role="alert" style={{ marginTop: "1rem" }}>
          <AlertCircleIcon size={18} />
          <span style={{ flex: 1 }}>{error}</span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onRetry}
          >
            Try Again
          </button>
        </div>
      )}

      {analysis && (
        <div className="stack-lg" style={{ marginTop: "1.25rem" }}>
          {/* Overall Score Summary + Disclaimer */}
          <div className="ats-overview-card">
            <ScoreRing
              score={analysis.overall_score}
              scoreBand={analysis.score_band}
            />

            <div className="ats-overview-details">
              <div className="ats-overview-badges">
                <span className="badge">Objective Score (0–100)</span>
                <span className={`ats-band-pill ${bandClassName(analysis.score_band)}`}>
                  {analysis.score_band}
                </span>
              </div>

              <h3 className="ats-overview-headline">
                {analysis.label}: {analysis.overall_score} / 100
              </h3>
              <p className="ats-disclaimer">{analysis.disclaimer}</p>
            </div>
          </div>

          {error && (
            <div className="alert alert-error" role="alert">
              <AlertCircleIcon size={16} />
              <span>{error}</span>
            </div>
          )}

          {/* Expandable Category Breakdowns */}
          <div>
            <div className="ats-breakdown-header">
              <div>
                <h3 className="subsection-title" style={{ marginBottom: 0 }}>
                  Category-Wise Breakdown (Objective Checks)
                </h3>
                <p className="section-subtitle">
                  Click any category to inspect passed checks, weak/missing items, and suggestions.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={toggleAll}
              >
                {allExpanded ? "Collapse All" : "Expand All"}
              </button>
            </div>

            <div className="ats-category-list">
              {categories.map((cat) => {
                const isExpanded = expandedCategories.has(cat.id);
                return (
                  <div key={cat.id} className="ats-category-item">
                    <button
                      type="button"
                      className="ats-category-trigger"
                      aria-expanded={isExpanded}
                      onClick={() => toggleCategory(cat.id)}
                    >
                      <div className="ats-category-main">
                        <div className="ats-category-title-row">
                          <span className="ats-category-name">{cat.name}</span>
                          <span className={`ats-status-pill ats-status-${cat.status}`}>
                            {statusLabel(cat.status)}
                          </span>
                        </div>
                        <div className="ats-bar-track" aria-hidden="true">
                          <div
                            className={`ats-bar-fill ats-status-${cat.status}`}
                            style={{ width: `${cat.percentage}%` }}
                          />
                        </div>
                      </div>

                      <div className="ats-category-right">
                        <span className="ats-category-score">
                          {cat.score} / {cat.max_score}
                        </span>
                        <ChevronDownIcon
                          size={16}
                          className={`ats-chevron ${isExpanded ? "ats-chevron-open" : ""}`}
                        />
                      </div>
                    </button>

                    {isExpanded && (
                      <div className="ats-category-details">
                        {cat.passed_checks.length > 0 && (
                          <div className="ats-detail-group">
                            <span className="ats-detail-label ats-detail-pass">
                              Passed Checks
                            </span>
                            <ul className="bullet-list ats-compact-list">
                              {cat.passed_checks.map((item, idx) => (
                                <li key={idx}>{item}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {cat.missing_or_weak.length > 0 && (
                          <div className="ats-detail-group">
                            <span className="ats-detail-label ats-detail-warn">
                              Missing or Weak
                            </span>
                            <ul className="bullet-list ats-compact-list">
                              {cat.missing_or_weak.map((item, idx) => (
                                <li key={idx}>{item}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {cat.suggestions.length > 0 && (
                          <div className="ats-detail-group">
                            <span className="ats-detail-label ats-detail-info">
                              How to Improve
                            </span>
                            <ul className="bullet-list ats-compact-list">
                              {cat.suggestions.map((item, idx) => (
                                <li key={idx}>{item}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Clearly Separated Objective Summary vs AI Qualitative Feedback */}
          <div className="ats-two-col">
            <div className="ats-panel">
              <div className="ats-panel-header">
                <CheckCircleIcon size={16} />
                <h3>Objective Check Summary</h3>
                <span className="ats-source-tag">Rule-Based</span>
              </div>

              <div className="stack-md">
                <FeedbackList
                  title="Key Strengths"
                  items={analysis.objective_analysis?.strengths}
                  emptyText="Complete more core sections to highlight strengths."
                  tone="positive"
                />
                <FeedbackList
                  title="Missing or Weak Areas"
                  items={analysis.objective_analysis?.missing_or_weak_sections}
                  emptyText="No weak or missing sections flagged by objective checks."
                  tone="warning"
                />
                <FeedbackList
                  title="Actionable Recommendations"
                  items={analysis.objective_analysis?.recommendations}
                  emptyText="All objective ATS checks look strong."
                  tone="neutral"
                />
              </div>
            </div>

            <div className="ats-panel">
              <div className="ats-panel-header">
                <SparklesIcon size={16} />
                <h3>AI Qualitative Feedback</h3>
                <span className="ats-source-tag ats-source-ai">
                  Groq AI · Does Not Affect Score
                </span>
              </div>

              {analysis.ai_feedback_status === "available" && analysis.ai_feedback ? (
                <div className="stack-md">
                  <FeedbackList
                    title="AI-Identified Strengths"
                    items={analysis.ai_feedback.strengths}
                    emptyText="No additional qualitative strengths noted."
                    tone="positive"
                  />
                  <FeedbackList
                    title="Areas Requiring Improvement"
                    items={analysis.ai_feedback.areas_for_improvement}
                    emptyText="No major qualitative issues noted."
                    tone="warning"
                  />
                  <FeedbackList
                    title="Actionable Recommendations"
                    items={analysis.ai_feedback.actionable_recommendations}
                    emptyText="No additional AI recommendations."
                    tone="neutral"
                  />
                </div>
              ) : (
                <div className="alert alert-warning" role="status">
                  <AlertCircleIcon size={18} />
                  <span>
                    {analysis.ai_feedback_notice ||
                      "AI qualitative feedback is currently unavailable. Showing deterministic objective checks only."}
                  </span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
