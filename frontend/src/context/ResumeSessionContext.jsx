import { createContext, useCallback, useContext, useMemo, useState } from "react";
import {
  analyzeResumeAts,
  deleteResumeSession,
  matchJobDescription,
} from "../services/api";

export const MIN_JOB_DESCRIPTION_CHARS = 20;
export const MAX_JOB_DESCRIPTION_CHARS = 15000;

const INITIAL_JOB_MATCH_FORM = {
  jobTitle: "",
  companyName: "",
  jobDescription: "",
};

const ResumeSessionContext = createContext(null);

export function ResumeSessionProvider({ children }) {
  const [sessionId, setSessionId] = useState(null);
  const [uploadMeta, setUploadMeta] = useState(null);
  const [structuredResume, setStructuredResume] = useState(null);
  const [extractedText, setExtractedText] = useState("");
  const [chatMessages, setChatMessages] = useState([]);
  const [atsAnalysis, setAtsAnalysis] = useState(null);
  const [isAnalyzingAts, setIsAnalyzingAts] = useState(false);
  const [atsError, setAtsError] = useState(null);
  const [jobMatchForm, setJobMatchForm] = useState(INITIAL_JOB_MATCH_FORM);
  const [jobMatchResult, setJobMatchResult] = useState(null);
  const [isMatchingJob, setIsMatchingJob] = useState(false);
  const [jobMatchError, setJobMatchError] = useState(null);
  const [isResetModalOpen, setIsResetModalOpen] = useState(false);
  const [isDeletingSession, setIsDeletingSession] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [sessionNotice, setSessionNotice] = useState(null);

  const setUploadedSession = useCallback(
    (uploadResponse) => {
      const previousSessionId = sessionId;

      setSessionId(uploadResponse.session_id);
      setUploadMeta({
        filename: uploadResponse.filename,
        pageCount: uploadResponse.page_count,
        characterCount: uploadResponse.character_count,
      });
      setStructuredResume(uploadResponse.structured_resume);
      setExtractedText(uploadResponse.extracted_text || "");
      setChatMessages([]);
      setAtsAnalysis(null);
      setAtsError(null);
      setIsAnalyzingAts(false);
      setJobMatchForm(INITIAL_JOB_MATCH_FORM);
      setJobMatchResult(null);
      setJobMatchError(null);
      setIsMatchingJob(false);
      setSessionNotice(null);
      setDeleteError(null);

      // Clean up any replaced session in the background without blocking navigation.
      if (previousSessionId && previousSessionId !== uploadResponse.session_id) {
        deleteResumeSession(previousSessionId).catch(() => {});
      }
    },
    [sessionId]
  );

  const appendChatMessage = useCallback((message) => {
    setChatMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        ...message,
      },
    ]);
  }, []);

  const clearLocalSession = useCallback((notice = null) => {
    setSessionId(null);
    setUploadMeta(null);
    setStructuredResume(null);
    setExtractedText("");
    setChatMessages([]);
    setAtsAnalysis(null);
    setAtsError(null);
    setIsAnalyzingAts(false);
    setJobMatchForm(INITIAL_JOB_MATCH_FORM);
    setJobMatchResult(null);
    setJobMatchError(null);
    setIsMatchingJob(false);
    setIsResetModalOpen(false);
    setDeleteError(null);
    setSessionNotice(notice);
  }, []);

  const loadAtsAnalysis = useCallback(
    async ({ refresh = false } = {}) => {
      if (!sessionId || isAnalyzingAts) return null;
      if (!refresh && atsAnalysis) return atsAnalysis;

      setIsAnalyzingAts(true);
      setAtsError(null);

      try {
        const result = await analyzeResumeAts(sessionId, { refresh });
        setAtsAnalysis(result);
        return result;
      } catch (error) {
        if (error.status === 404) {
          setAtsError(
            "This resume session expired on the server. Please upload your resume again."
          );
        } else {
          setAtsError(
            error.message || "Unable to compute ATS compatibility analysis."
          );
        }
        return null;
      } finally {
        setIsAnalyzingAts(false);
      }
    },
    [sessionId, isAnalyzingAts, atsAnalysis]
  );

  const runJobMatch = useCallback(
    async ({ refresh = false } = {}) => {
      if (!sessionId || isMatchingJob) return null;
      const trimmedDesc = jobMatchForm.jobDescription.trim();
      if (!trimmedDesc) {
        setJobMatchError("Please paste a job description to analyze.");
        return null;
      }
      if (trimmedDesc.length < MIN_JOB_DESCRIPTION_CHARS) {
        setJobMatchError(
          `Please provide a more complete job description (at least ${MIN_JOB_DESCRIPTION_CHARS} characters).`
        );
        return null;
      }
      if (trimmedDesc.length > MAX_JOB_DESCRIPTION_CHARS) {
        setJobMatchError(
          `Job description exceeds the maximum allowed length of ${MAX_JOB_DESCRIPTION_CHARS.toLocaleString()} characters.`
        );
        return null;
      }

      setIsMatchingJob(true);
      setJobMatchError(null);

      try {
        const result = await matchJobDescription(
          sessionId,
          {
            jobTitle: jobMatchForm.jobTitle.trim(),
            companyName: jobMatchForm.companyName.trim(),
            jobDescription: trimmedDesc,
          },
          { refresh }
        );
        setJobMatchResult(result);
        return result;
      } catch (error) {
        if (error.status === 404) {
          setJobMatchError(
            "This resume session expired on the server. Please upload your resume again."
          );
        } else {
          setJobMatchError(
            error.message || "Unable to compare resume against this job description."
          );
        }
        return null;
      } finally {
        setIsMatchingJob(false);
      }
    },
    [sessionId, isMatchingJob, jobMatchForm]
  );

  const clearJobMatch = useCallback(() => {
    setJobMatchForm(INITIAL_JOB_MATCH_FORM);
    setJobMatchResult(null);
    setJobMatchError(null);
  }, []);

  const openResetModal = useCallback(() => {
    setDeleteError(null);
    setIsResetModalOpen(true);
  }, []);

  const closeResetModal = useCallback(() => {
    if (isDeletingSession) return;
    setDeleteError(null);
    setIsResetModalOpen(false);
  }, [isDeletingSession]);

  const confirmDeleteSession = useCallback(async () => {
    if (!sessionId) {
      clearLocalSession("Session cleared.");
      return true;
    }

    setIsDeletingSession(true);
    setDeleteError(null);

    try {
      await deleteResumeSession(sessionId);
      clearLocalSession(
        "Your resume session and chat history were deleted."
      );
      return true;
    } catch (error) {
      // If backend already expired or restarted (404), clear local UI state gracefully.
      if (error.status === 404) {
        clearLocalSession(
          "Your previous session had already expired on the server and has been reset."
        );
        return true;
      }
      setDeleteError(
        error.message || "Failed to delete the session. Please try again."
      );
      return false;
    } finally {
      setIsDeletingSession(false);
    }
  }, [sessionId, clearLocalSession]);

  const value = useMemo(
    () => ({
      sessionId,
      hasActiveSession: Boolean(sessionId && structuredResume),
      uploadMeta,
      structuredResume,
      extractedText,
      chatMessages,
      atsAnalysis,
      isAnalyzingAts,
      atsError,
      jobMatchForm,
      jobMatchResult,
      isMatchingJob,
      jobMatchError,
      isResetModalOpen,
      isDeletingSession,
      deleteError,
      sessionNotice,
      setUploadedSession,
      appendChatMessage,
      loadAtsAnalysis,
      setJobMatchForm,
      runJobMatch,
      clearJobMatch,
      clearLocalSession,
      setSessionNotice,
      openResetModal,
      closeResetModal,
      confirmDeleteSession,
    }),
    [
      sessionId,
      uploadMeta,
      structuredResume,
      extractedText,
      chatMessages,
      atsAnalysis,
      isAnalyzingAts,
      atsError,
      jobMatchForm,
      jobMatchResult,
      isMatchingJob,
      jobMatchError,
      isResetModalOpen,
      isDeletingSession,
      deleteError,
      sessionNotice,
      setUploadedSession,
      appendChatMessage,
      loadAtsAnalysis,
      runJobMatch,
      clearJobMatch,
      clearLocalSession,
      openResetModal,
      closeResetModal,
      confirmDeleteSession,
    ]
  );

  return (
    <ResumeSessionContext.Provider value={value}>
      {children}
    </ResumeSessionContext.Provider>
  );
}

export function useResumeSession() {
  const ctx = useContext(ResumeSessionContext);
  if (!ctx) {
    throw new Error(
      "useResumeSession must be used inside a ResumeSessionProvider."
    );
  }
  return ctx;
}
