import {
  MAX_JOB_DESCRIPTION_CHARS,
  MIN_JOB_DESCRIPTION_CHARS,
} from "../../context/ResumeSessionContext";
import {
  AlertCircleIcon,
  BriefcaseIcon,
  CheckCircleIcon,
  GraduationCapIcon,
  RefreshIcon,
  SparklesIcon,
  TargetIcon,
} from "../Icons";

function matchBandClass(band) {
  if (band === "Strong Match") return "ats-band-strong";
  if (band === "Moderate Match") return "ats-band-good";
  return "ats-band-weak";
}

function requirementStatusMeta(status) {
  switch (status) {
    case "met":
      return { label: "Met", className: "ats-status-strong" };
    case "partial":
      return { label: "Partial", className: "ats-status-fair" };
    case "not_specified":
      return { label: "Not Specified in JD", className: "jm-status-neutral" };
    case "undetermined":
      return { label: "Undetermined", className: "ats-status-fair" };
    default:
      return { label: "Missing", className: "ats-status-weak" };
  }
}

function categoryStatusMeta(status) {
  if (status === "strong" || status === "not_specified") {
    return {
      label: status === "not_specified" ? "Not Specified" : "Strong",
      className: status === "not_specified" ? "jm-status-neutral" : "ats-status-strong",
      barClassName: "ats-status-strong",
    };
  }
  if (status === "partial") {
    return { label: "Partial", className: "ats-status-fair", barClassName: "ats-status-fair" };
  }
  return { label: "Low", className: "ats-status-weak", barClassName: "ats-status-weak" };
}

function MatchScoreRing({ score, matchBand }) {
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, Number(score) || 0));
  const strokeDashoffset = circumference * (1 - clamped / 100);

  return (
    <div className="ats-ring-wrapper">
      <svg
        className={`ats-ring ${matchBandClass(matchBand)}`}
        width="132"
        height="132"
        viewBox="0 0 132 132"
        role="img"
        aria-label={`Job Description Match Score: ${clamped} out of 100`}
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

export default function JobMatchSection({
  form,
  onFormChange,
  result,
  isLoading,
  error,
  onAnalyze,
  onRefresh,
  onClear,
}) {
  const handleSubmit = (event) => {
    event.preventDefault();
    onAnalyze();
  };

  const trimmedLength = form.jobDescription.trim().length;

  const exactMatches = result?.skills_comparison?.exact_matches || [];
  const partialMatches = result?.skills_comparison?.partial_matches || [];
  const missingSkills = result?.skills_comparison?.missing_skills || [];
  const requiredMissing = missingSkills.filter((s) => s.priority === "required");
  const preferredMissing = missingSkills.filter((s) => s.priority === "preferred");
  const skillGroups = result?.skills_comparison?.skill_groups || [];

  return (
    <div className="stack-lg">
      {/* Input Form Card */}
      <section className="card dashboard-section" aria-labelledby="job-match-heading">
        <div className="section-header">
          <span className="section-icon" aria-hidden="true">
            <TargetIcon size={18} />
          </span>
          <div>
            <h2 id="job-match-heading" className="section-title">
              Job Description Matching
            </h2>
            <p className="section-subtitle">
              Compare your currently uploaded resume against a specific job posting using
              transparent deterministic checks and grounded AI notes.
            </p>
          </div>
        </div>

        <form className="jm-form" onSubmit={handleSubmit}>
          <div className="jm-input-row">
            <div className="jm-field">
              <label htmlFor="jd-job-title" className="jm-label">
                Job Title <span className="jm-optional">(Optional)</span>
              </label>
              <input
                id="jd-job-title"
                type="text"
                className="jm-input"
                placeholder="e.g., Backend Software Engineer"
                maxLength={150}
                value={form.jobTitle}
                disabled={isLoading}
                onChange={(event) =>
                  onFormChange((prev) => ({ ...prev, jobTitle: event.target.value }))
                }
              />
            </div>

            <div className="jm-field">
              <label htmlFor="jd-company-name" className="jm-label">
                Company Name <span className="jm-optional">(Optional)</span>
              </label>
              <input
                id="jd-company-name"
                type="text"
                className="jm-input"
                placeholder="e.g., Acme Technologies"
                maxLength={150}
                value={form.companyName}
                disabled={isLoading}
                onChange={(event) =>
                  onFormChange((prev) => ({ ...prev, companyName: event.target.value }))
                }
              />
            </div>
          </div>

          <div className="jm-field">
            <div className="jm-label-row">
              <label htmlFor="jd-description" className="jm-label">
                Job Description <span className="jm-required">*</span>
              </label>
              <span className="jm-char-count">
                {form.jobDescription.length.toLocaleString()} /{" "}
                {MAX_JOB_DESCRIPTION_CHARS.toLocaleString()} chars
              </span>
            </div>
            <textarea
              id="jd-description"
              className="jm-textarea"
              rows={7}
              placeholder="Paste the job description here (requirements, responsibilities, preferred skills, education)..."
              maxLength={MAX_JOB_DESCRIPTION_CHARS}
              value={form.jobDescription}
              disabled={isLoading}
              onChange={(event) =>
                onFormChange((prev) => ({ ...prev, jobDescription: event.target.value }))
              }
            />
            {trimmedLength > 0 && trimmedLength < MIN_JOB_DESCRIPTION_CHARS && (
              <p className="jm-field-hint">
                Enter at least {MIN_JOB_DESCRIPTION_CHARS} characters so the matcher can analyze the job posting.
              </p>
            )}
          </div>

          <div className="jm-form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isLoading}
            >
              <TargetIcon size={16} />
              <span>{isLoading ? "Analyzing Match..." : "Analyze Match"}</span>
            </button>

            {(form.jobTitle || form.companyName || form.jobDescription || result) && (
              <button
                type="button"
                className="btn btn-secondary"
                disabled={isLoading}
                onClick={onClear}
              >
                Clear
              </button>
            )}
          </div>
        </form>

        {isLoading && (
          <div className="upload-progress-box" role="status" aria-live="polite">
            <span className="spinner" aria-hidden="true" />
            <div>
              <p className="upload-progress-title">
                Comparing your resume against the job description...
              </p>
              <p className="upload-progress-subtitle">
                Evaluating required skills, partial matches, experience, education, and keywords.
              </p>
            </div>
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert" style={{ marginTop: "1rem" }}>
            <AlertCircleIcon size={18} />
            <span>{error}</span>
          </div>
        )}
      </section>

      {/* Results View */}
      {result && (
        <>
          {/* A. Overall Job Match Score */}
          <section className="card dashboard-section">
            <div className="ats-section-top">
              <div>
                <h2 className="section-title">
                  {result.label}
                  {result.job_title ? ` — ${result.job_title}` : ""}
                  {result.company_name ? ` @ ${result.company_name}` : ""}
                </h2>
                <p className="section-subtitle">
                  Separate from your general ATS Compatibility Score; measures alignment with this specific posting.
                </p>
              </div>

              <div className="toolbar-actions">
                {result.cached && <span className="badge">Cached Match</span>}
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={isLoading}
                  onClick={onRefresh}
                >
                  <RefreshIcon size={14} />
                  <span>Re-run Analysis</span>
                </button>
              </div>
            </div>

            <div className="ats-overview-card" style={{ marginTop: "1rem" }}>
              <MatchScoreRing
                score={result.overall_score}
                matchBand={result.match_band}
              />
              <div className="ats-overview-details">
                <div className="ats-overview-badges">
                  <span className="badge">Deterministic Score (0–100)</span>
                  <span className={`ats-band-pill ${matchBandClass(result.match_band)}`}>
                    {result.match_band}
                  </span>
                </div>
                <h3 className="ats-overview-headline">
                  {result.label}: {result.overall_score} / 100
                </h3>
                <p className="ats-disclaimer">{result.score_explanation}</p>
              </div>
            </div>

            {/* Category-wise scores */}
            <div className="jm-cat-grid">
              {result.category_scores.map((cat) => {
                const meta = categoryStatusMeta(cat.status);
                return (
                  <article key={cat.id} className="jm-cat-card">
                    <div className="jm-cat-top">
                      <h3 className="jm-cat-name">{cat.name}</h3>
                      <span className="ats-category-score">
                        {cat.score} / {cat.max_score}
                      </span>
                    </div>
                    <div className="ats-bar-track" aria-hidden="true">
                      <div
                        className={`ats-bar-fill ${meta.barClassName}`}
                        style={{ width: `${cat.percentage}%` }}
                      />
                    </div>
                    <div className="jm-cat-footer">
                      <span className={`ats-status-pill ${meta.className}`}>
                        {meta.label}
                      </span>
                    </div>
                    <p className="jm-cat-explain">{cat.explanation}</p>
                  </article>
                );
              })}
            </div>
          </section>

          {/* B & C. Skills Comparison */}
          <section className="card dashboard-section">
            <div className="section-header">
              <span className="section-icon" aria-hidden="true">
                <CheckCircleIcon size={18} />
              </span>
              <div>
                <h2 className="section-title">Skills Comparison</h2>
                <p className="section-subtitle">
                  Required skills carry 2x weight compared to preferred skills. Related skills are marked partial and never treated as identical.
                </p>
              </div>
            </div>

            <div className="jm-skills-columns">
              {/* Exact Matches */}
              <div className="jm-skill-panel jm-panel-match">
                <h3 className="subsection-title">
                  Matching Skills ({exactMatches.length})
                </h3>
                {exactMatches.length > 0 ? (
                  <ul className="jm-skill-detail-list">
                    {exactMatches.map((item) => (
                      <li key={item.skill} className="jm-skill-detail-item">
                        <div className="jm-skill-item-top">
                          <span className="tag-pill jm-pill-match">{item.skill}</span>
                          <span className="jm-priority-tag">{item.priority}</span>
                        </div>
                        <span className="jm-evidence-text">Found in: {item.evidence}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="empty-inline">
                    No exact skill matches detected between the job description and resume.
                  </p>
                )}
              </div>

              {/* Missing Skills */}
              <div className="jm-skill-panel jm-panel-miss">
                <h3 className="subsection-title">
                  Missing Skills ({missingSkills.length})
                </h3>
                {missingSkills.length === 0 ? (
                  <p className="empty-inline">
                    No unconfirmed skills missing from the detected job requirements.
                  </p>
                ) : (
                  <div className="stack-md">
                    {requiredMissing.length > 0 && (
                      <div>
                        <span className="jm-sublabel jm-sublabel-req">
                          Required Missing ({requiredMissing.length})
                        </span>
                        <ul className="tag-list" style={{ marginTop: "0.35rem" }}>
                          {requiredMissing.map((item) => (
                            <li key={item.skill} className="tag-pill jm-pill-miss">
                              {item.skill}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {preferredMissing.length > 0 && (
                      <div>
                        <span className="jm-sublabel jm-sublabel-pref">
                          Preferred / Nice-to-Have Missing ({preferredMissing.length})
                        </span>
                        <ul className="tag-list" style={{ marginTop: "0.35rem" }}>
                          {preferredMissing.map((item) => (
                            <li key={item.skill} className="tag-pill tag-pill-subtle">
                              {item.skill}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Conservative Partial Matches */}
            {partialMatches.length > 0 && (
              <div className="jm-partial-block">
                <h3 className="subsection-title">
                  Conservative Partial Matches ({partialMatches.length})
                </h3>
                <ul className="jm-partial-list">
                  {partialMatches.map((item) => (
                    <li key={item.jd_skill} className="jm-partial-card">
                      <div className="jm-skill-item-top">
                        <strong>
                          JD: {item.jd_skill} ↔ Resume: {item.resume_skill}
                        </strong>
                        <span className="jm-priority-tag">{item.priority}</span>
                      </div>
                      <p className="jm-evidence-text">{item.reason}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Grouped Skill View */}
            {skillGroups.length > 0 && (
              <div className="jm-groups-block">
                <h3 className="subsection-title">Skills Grouped by Domain</h3>
                <div className="jm-groups-grid">
                  {skillGroups.map((group) => (
                    <div key={group.group_name} className="entry-card">
                      <h4 className="jm-group-title">{group.group_name}</h4>
                      <p className="jm-group-line">
                        <strong>Matched:</strong>{" "}
                        {group.matched.length ? group.matched.join(", ") : "None"}
                      </p>
                      {group.partial.length > 0 && (
                        <p className="jm-group-line">
                          <strong>Partial:</strong> {group.partial.join(", ")}
                        </p>
                      )}
                      <p className="jm-group-line">
                        <strong>Missing:</strong>{" "}
                        {group.missing.length ? group.missing.join(", ") : "None"}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>

          {/* D & E. Experience & Education Comparisons */}
          <div className="dashboard-two-col">
            <section className="card dashboard-section">
              <div className="section-header">
                <span className="section-icon" aria-hidden="true">
                  <BriefcaseIcon size={18} />
                </span>
                <div style={{ flex: 1 }}>
                  <div className="jm-compare-head">
                    <h2 className="section-title">Experience Comparison</h2>
                    <span
                      className={`ats-status-pill ${
                        requirementStatusMeta(result.experience_comparison.status).className
                      }`}
                    >
                      {requirementStatusMeta(result.experience_comparison.status).label}
                    </span>
                  </div>
                </div>
              </div>
              <dl className="jm-compare-dl">
                <div>
                  <dt>Job Requirement</dt>
                  <dd>{result.experience_comparison.jd_requirement || "Not specified"}</dd>
                </div>
                <div>
                  <dt>Resume Evidence</dt>
                  <dd>{result.experience_comparison.resume_evidence}</dd>
                </div>
                <div>
                  <dt>Assessment</dt>
                  <dd>{result.experience_comparison.explanation}</dd>
                </div>
              </dl>
            </section>

            <section className="card dashboard-section">
              <div className="section-header">
                <span className="section-icon" aria-hidden="true">
                  <GraduationCapIcon size={18} />
                </span>
                <div style={{ flex: 1 }}>
                  <div className="jm-compare-head">
                    <h2 className="section-title">Education Comparison</h2>
                    <span
                      className={`ats-status-pill ${
                        requirementStatusMeta(result.education_comparison.status).className
                      }`}
                    >
                      {requirementStatusMeta(result.education_comparison.status).label}
                    </span>
                  </div>
                </div>
              </div>
              <dl className="jm-compare-dl">
                <div>
                  <dt>Job Requirement</dt>
                  <dd>{result.education_comparison.jd_requirement || "Not specified"}</dd>
                </div>
                <div>
                  <dt>Resume Evidence</dt>
                  <dd>{result.education_comparison.resume_evidence}</dd>
                </div>
                <div>
                  <dt>Assessment</dt>
                  <dd>{result.education_comparison.explanation}</dd>
                </div>
              </dl>
            </section>
          </div>

          {/* F. Keyword Analysis */}
          <section className="card dashboard-section">
            <div className="section-header">
              <div>
                <h2 className="section-title">
                  JD Keyword Analysis ({result.keyword_analysis.coverage_percentage}% coverage)
                </h2>
                <p className="section-subtitle">{result.keyword_analysis.note}</p>
              </div>
            </div>

            <div className="jm-skills-columns">
              <div>
                <h3 className="subsection-title">
                  Matched Role Keywords ({result.keyword_analysis.matched_keywords.length})
                </h3>
                {result.keyword_analysis.matched_keywords.length > 0 ? (
                  <ul className="tag-list">
                    {result.keyword_analysis.matched_keywords.map((kw) => (
                      <li key={kw} className="tag-pill jm-pill-match">
                        {kw}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="empty-inline">No additional role keywords matched.</p>
                )}
              </div>

              <div>
                <h3 className="subsection-title">
                  Missing Role Keywords ({result.keyword_analysis.missing_keywords.length})
                </h3>
                {result.keyword_analysis.missing_keywords.length > 0 ? (
                  <ul className="tag-list">
                    {result.keyword_analysis.missing_keywords.map((kw) => (
                      <li key={kw} className="tag-pill tag-pill-subtle">
                        {kw}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="empty-inline">All extracted role keywords appeared in your resume.</p>
                )}
              </div>
            </div>
          </section>

          {/* G. Improvement Suggestions (Objective vs AI) */}
          <section className="card dashboard-section">
            <div className="ats-two-col">
              <div className="ats-panel">
                <div className="ats-panel-header">
                  <CheckCircleIcon size={16} />
                  <h3>Objective Improvement Suggestions</h3>
                  <span className="ats-source-tag">Rule-Based</span>
                </div>

                {result.objective_suggestions.length > 0 ? (
                  <ul className="bullet-list ats-compact-list">
                    {result.objective_suggestions.map((tip, idx) => (
                      <li key={idx}>{tip}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="empty-inline">
                    Strong overall alignment across skills, experience, education, and keywords.
                  </p>
                )}
              </div>

              <div className="ats-panel">
                <div className="ats-panel-header">
                  <SparklesIcon size={16} />
                  <h3>AI Qualitative Interpretation</h3>
                  <span className="ats-source-tag ats-source-ai">
                    Groq AI · Does Not Affect Score
                  </span>
                </div>

                {result.ai_status === "available" && result.ai_insights ? (
                  <div className="stack-md">
                    <div className="ats-feedback-box ats-feedback-neutral">
                      <h4 className="ats-feedback-title">Overall Interpretation</h4>
                      <p className="entry-description" style={{ marginTop: 0 }}>
                        {result.ai_insights.overall_interpretation}
                      </p>
                    </div>

                    {result.ai_insights.experience_notes && (
                      <div className="ats-feedback-box ats-feedback-positive">
                        <h4 className="ats-feedback-title">Experience Notes</h4>
                        <p className="entry-description" style={{ marginTop: 0 }}>
                          {result.ai_insights.experience_notes}
                        </p>
                      </div>
                    )}

                    {result.ai_insights.education_notes && (
                      <div className="ats-feedback-box ats-feedback-positive">
                        <h4 className="ats-feedback-title">Education Notes</h4>
                        <p className="entry-description" style={{ marginTop: 0 }}>
                          {result.ai_insights.education_notes}
                        </p>
                      </div>
                    )}

                    <div className="ats-feedback-box ats-feedback-warning">
                      <h4 className="ats-feedback-title">Actionable Suggestions</h4>
                      {result.ai_insights.improvement_suggestions.length > 0 ? (
                        <ul className="bullet-list ats-compact-list">
                          {result.ai_insights.improvement_suggestions.map((tip, idx) => (
                            <li key={idx}>{tip}</li>
                          ))}
                        </ul>
                      ) : (
                        <p className="empty-inline">No extra AI suggestions.</p>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="alert alert-warning" role="status">
                    <AlertCircleIcon size={18} />
                    <span>
                      {result.ai_notice ||
                        "AI qualitative interpretation is currently unavailable. Showing deterministic comparison only."}
                    </span>
                  </div>
                )}
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
