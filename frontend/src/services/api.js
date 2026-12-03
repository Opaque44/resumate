/**
 * Centralized API client for communicating with the ResuMate FastAPI backend.
 * Reads the public backend URL strictly from import.meta.env.VITE_API_URL.
 */

const DEFAULT_API_URL = "http://localhost:8000";

export function getApiBaseUrl() {
  const configured = import.meta.env.VITE_API_URL;
  if (typeof configured === "string") {
    const trimmed = configured.trim().replace(/\/+$/, "");
    // Empty or "/" uses same-origin relative URLs (for Nginx reverse-proxy in Docker).
    if (trimmed === "" || configured.trim() === "/") {
      return "";
    }
    return trimmed;
  }
  return DEFAULT_API_URL;
}

export class ApiError extends Error {
  constructor(message, { status = 0, errorCode = "api_error" } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function parseJsonSafely(response) {
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return null;
  }
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export async function apiRequest(path, options = {}) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new ApiError(
      "Unable to reach the ResuMate backend. Make sure the API server is running.",
      { status: 0, errorCode: "network_error" }
    );
  }

  const payload = await parseJsonSafely(response);

  if (!response.ok) {
    const detail =
      payload?.detail || `Request failed with status ${response.status}.`;
    const errorCode = payload?.error_code || `http_${response.status}`;
    throw new ApiError(detail, {
      status: response.status,
      errorCode,
    });
  }

  return payload;
}

export function checkBackendHealth() {
  return apiRequest("/api/health", { method: "GET" });
}

export function uploadResume(file) {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest("/api/resume/upload", {
    method: "POST",
    body: formData,
  });
}

export function sendChatMessage(sessionId, question) {
  return apiRequest("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      session_id: sessionId,
      question,
    }),
  });
}

export function deleteResumeSession(sessionId) {
  return apiRequest(`/api/resume/${encodeURIComponent(sessionId)}`, {
    method: "DELETE",
  });
}

export function analyzeResumeAts(sessionId, { refresh = false } = {}) {
  const query = refresh ? "?refresh=true" : "";
  return apiRequest(`/api/resume/${encodeURIComponent(sessionId)}/ats${query}`, {
    method: "POST",
  });
}

export function matchJobDescription(
  sessionId,
  { jobTitle = "", companyName = "", jobDescription },
  { refresh = false } = {}
) {
  const query = refresh ? "?refresh=true" : "";
  return apiRequest(`/api/resume/${encodeURIComponent(sessionId)}/match${query}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      job_title: jobTitle || null,
      company_name: companyName || null,
      job_description: jobDescription,
    }),
  });
}
