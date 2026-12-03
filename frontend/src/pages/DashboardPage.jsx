import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChartIcon,
  FileTextIcon,
  MessageSquareIcon,
  TargetIcon,
  TrashIcon,
  UploadIcon,
} from "../components/Icons";
import AtsAnalysisSection from "../components/dashboard/AtsAnalysisSection";
import CertificationsSection from "../components/dashboard/CertificationsSection";
import EducationSection from "../components/dashboard/EducationSection";
import ExperienceSection from "../components/dashboard/ExperienceSection";
import ExtractedTextPreview from "../components/dashboard/ExtractedTextPreview";
import JobMatchSection from "../components/dashboard/JobMatchSection";
import PersonalInfoCard from "../components/dashboard/PersonalInfoCard";
import ProjectsSection from "../components/dashboard/ProjectsSection";
import SkillsSection from "../components/dashboard/SkillsSection";
import { useResumeSession } from "../context/ResumeSessionContext";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

export default function DashboardPage() {
  useDocumentTitle("Dashboard");
  const [activeTab, setActiveTab] = useState("overview");

  const {
    hasActiveSession,
    uploadMeta,
    structuredResume,
    extractedText,
    atsAnalysis,
    isAnalyzingAts,
    atsError,
    loadAtsAnalysis,
    jobMatchForm,
    setJobMatchForm,
    jobMatchResult,
    isMatchingJob,
    jobMatchError,
    runJobMatch,
    clearJobMatch,
    openResetModal,
  } = useResumeSession();

  useEffect(() => {
    if (hasActiveSession && !atsAnalysis && !isAnalyzingAts && !atsError) {
      loadAtsAnalysis();
    }
  }, [hasActiveSession, atsAnalysis, isAnalyzingAts, atsError, loadAtsAnalysis]);

  if (!hasActiveSession) {
    return (
      <section className="card empty-page-card">
        <span className="empty-page-icon" aria-hidden="true">
          <FileTextIcon size={28} />
        </span>
        <h1 className="page-title">No resume uploaded yet</h1>
        <p className="page-subtitle" style={{ marginInline: "auto" }}>
          Upload a PDF resume on the home page to view your structured
          dashboard, ATS compatibility score, job description matcher, and AI
          assistant.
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

  return (
    <div className="stack-lg">
      <section className="card dashboard-toolbar">
        <div>
          <span className="badge">Structured Resume Dashboard</span>
          <h1 className="page-title" style={{ marginTop: "0.5rem" }}>
            {structuredResume.personal_info?.name ||
              uploadMeta?.filename ||
              "Resume Overview"}
          </h1>
          <p className="toolbar-meta">
            Source file: <strong>{uploadMeta?.filename}</strong>
            {uploadMeta?.pageCount ? ` · ${uploadMeta.pageCount} page(s)` : ""}
            {uploadMeta?.characterCount
              ? ` · ${uploadMeta.characterCount.toLocaleString()} characters`
              : ""}
          </p>
        </div>

        <div className="toolbar-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setActiveTab("job-match")}
          >
            <TargetIcon size={16} />
            <span>Match Job Description</span>
          </button>
          <Link to="/chat" className="btn btn-primary">
            <MessageSquareIcon size={16} />
            <span>Ask AI About Resume</span>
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

      <div className="dashboard-tabs" role="tablist" aria-label="Dashboard sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "overview"}
          className={`dashboard-tab ${activeTab === "overview" ? "active" : ""}`}
          onClick={() => setActiveTab("overview")}
        >
          <BarChartIcon size={16} />
          <span>Resume &amp; ATS Score</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "job-match"}
          className={`dashboard-tab ${activeTab === "job-match" ? "active" : ""}`}
          onClick={() => setActiveTab("job-match")}
        >
          <TargetIcon size={16} />
          <span>Job Description Match</span>
          {jobMatchResult && (
            <span className="dashboard-tab-pill">{jobMatchResult.overall_score}%</span>
          )}
        </button>
      </div>

      {activeTab === "overview" ? (
        <>
          <AtsAnalysisSection
            analysis={atsAnalysis}
            isLoading={isAnalyzingAts}
            error={atsError}
            onRetry={() => loadAtsAnalysis({ refresh: false })}
            onRefresh={() => loadAtsAnalysis({ refresh: true })}
          />

          <PersonalInfoCard personalInfo={structuredResume.personal_info} />
          <SkillsSection skills={structuredResume.skills} />

          <div className="dashboard-two-col">
            <ExperienceSection experience={structuredResume.work_experience} />
            <ProjectsSection projects={structuredResume.projects} />
          </div>

          <div className="dashboard-two-col">
            <EducationSection education={structuredResume.education} />
            <CertificationsSection
              certifications={structuredResume.certifications}
            />
          </div>

          <ExtractedTextPreview extractedText={extractedText} />
        </>
      ) : (
        <JobMatchSection
          form={jobMatchForm}
          onFormChange={setJobMatchForm}
          result={jobMatchResult}
          isLoading={isMatchingJob}
          error={jobMatchError}
          onAnalyze={() => runJobMatch({ refresh: false })}
          onRefresh={() => runJobMatch({ refresh: true })}
          onClear={clearJobMatch}
        />
      )}
    </div>
  );
}
