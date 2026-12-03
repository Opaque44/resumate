"""Thread-safe in-memory session storage for uploaded resumes and chat history."""

import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Literal

from fastapi import status

from app.schemas.resume import ResumeData

if TYPE_CHECKING:
    from app.schemas.ats import AtsAnalysisResponse
    from app.schemas.job_match import JobMatchResponse


class SessionNotFoundError(Exception):
    """Raised when a session ID does not exist or has expired."""

    def __init__(
        self,
        detail: str = "Resume session was not found or has expired. Please upload your resume again.",
        status_code: int = status.HTTP_404_NOT_FOUND,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class SessionCapacityError(Exception):
    """Raised when the maximum number of active in-memory sessions is reached."""

    def __init__(
        self,
        detail: str = "Maximum active session capacity reached. Please try again later or delete an existing session.",
        status_code: int = status.HTTP_503_SERVICE_UNAVAILABLE,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class ChatTurn:
    """Single message turn stored in a session's conversation history."""

    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime


@dataclass
class ResumeSession:
    """In-memory session holding a single uploaded resume and its chat history."""

    session_id: str
    filename: str
    extracted_text: str
    structured_resume: ResumeData
    created_at: datetime
    last_activity_at: datetime
    page_count: int = 1
    conversation_history: list[ChatTurn] = field(default_factory=list)
    ats_analysis: "AtsAnalysisResponse | None" = None
    job_match_cache: OrderedDict[str, "JobMatchResponse"] = field(default_factory=OrderedDict)


@dataclass(frozen=True)
class SessionContextSnapshot:
    """Read-only snapshot of a session's resume context and bounded chat history."""

    session_id: str
    filename: str
    extracted_text: str
    structured_resume: ResumeData
    page_count: int
    conversation_history: tuple[ChatTurn, ...]
    ats_analysis: "AtsAnalysisResponse | None" = None


class SessionStore:
    """In-memory session manager with TTL expiration, capacity cap, and history limits.

    All sessions live in server memory only and are lost when the backend restarts.
    """

    def __init__(
        self,
        *,
        ttl_minutes: int = 30,
        max_sessions: int = 100,
        max_chat_history: int = 20,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._ttl = timedelta(minutes=ttl_minutes)
        self._max_sessions = max_sessions
        self._max_chat_history = max_chat_history
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.RLock()
        self._sessions: dict[str, ResumeSession] = {}

    def _now(self) -> datetime:
        return self._clock()

    @staticmethod
    def _ensure_valid_uuid4(session_id: str) -> str:
        """Validate strict UUID4 format before looking up a session; raise generic 404 on mismatch."""
        try:
            parsed = uuid.UUID(session_id, version=4)
        except (ValueError, AttributeError, TypeError) as exc:
            raise SessionNotFoundError() from exc

        if str(parsed) != session_id.lower():
            raise SessionNotFoundError()
        return str(parsed)

    def _is_expired(self, session: ResumeSession, now: datetime) -> bool:
        return (now - session.last_activity_at) >= self._ttl

    def _cleanup_expired_locked(self, now: datetime) -> int:
        """Remove all expired sessions while holding self._lock."""
        expired_ids = [
            sid
            for sid, session in self._sessions.items()
            if self._is_expired(session, now)
        ]
        for sid in expired_ids:
            del self._sessions[sid]
        return len(expired_ids)

    def ensure_capacity(self) -> None:
        """Purge expired sessions and verify space remains for a new session."""
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)
            if len(self._sessions) >= self._max_sessions:
                raise SessionCapacityError()

    def create_session(
        self,
        *,
        filename: str,
        extracted_text: str,
        structured_resume: ResumeData,
        page_count: int = 1,
    ) -> ResumeSession:
        """Create and store a new resume session after purging expired sessions."""
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)
            if len(self._sessions) >= self._max_sessions:
                raise SessionCapacityError()

            session_id = str(uuid.uuid4())
            session = ResumeSession(
                session_id=session_id,
                filename=filename,
                extracted_text=extracted_text,
                structured_resume=structured_resume,
                created_at=now,
                last_activity_at=now,
                page_count=page_count,
            )
            self._sessions[session_id] = session
            return session

    def get_session_context(self, session_id: str) -> SessionContextSnapshot:
        """Return an immutable context snapshot for an active session and refresh activity."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            session = self._sessions.get(normalized_id)
            if session is None:
                raise SessionNotFoundError()

            session.last_activity_at = now
            return SessionContextSnapshot(
                session_id=session.session_id,
                filename=session.filename,
                extracted_text=session.extracted_text,
                structured_resume=session.structured_resume,
                page_count=session.page_count,
                conversation_history=tuple(session.conversation_history),
                ats_analysis=session.ats_analysis,
            )

    def save_ats_analysis(
        self,
        *,
        session_id: str,
        ats_analysis: "AtsAnalysisResponse",
    ) -> None:
        """Cache computed ATS analysis on an active session."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            session = self._sessions.get(normalized_id)
            if session is None:
                raise SessionNotFoundError()

            session.ats_analysis = ats_analysis
            session.last_activity_at = now

    def get_cached_job_match(
        self,
        *,
        session_id: str,
        cache_key: str,
    ) -> "JobMatchResponse | None":
        """Return cached job match response for a specific JD hash key if present."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            session = self._sessions.get(normalized_id)
            if session is None:
                raise SessionNotFoundError()

            session.last_activity_at = now
            cached = session.job_match_cache.get(cache_key)
            if cached is not None:
                session.job_match_cache.move_to_end(cache_key)
            return cached

    def save_job_match(
        self,
        *,
        session_id: str,
        cache_key: str,
        match_response: "JobMatchResponse",
        max_entries: int = 5,
    ) -> None:
        """Cache a bounded number of job match responses per session."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            session = self._sessions.get(normalized_id)
            if session is None:
                raise SessionNotFoundError()

            session.job_match_cache[cache_key] = match_response
            session.job_match_cache.move_to_end(cache_key)
            while len(session.job_match_cache) > max_entries:
                session.job_match_cache.popitem(last=False)
            session.last_activity_at = now

    def append_chat_turns(
        self,
        *,
        session_id: str,
        user_question: str,
        assistant_answer: str,
    ) -> None:
        """Append user/assistant turns to a session and trim to max_chat_history."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            session = self._sessions.get(normalized_id)
            if session is None:
                raise SessionNotFoundError()

            session.conversation_history.append(
                ChatTurn(role="user", content=user_question, timestamp=now)
            )
            session.conversation_history.append(
                ChatTurn(role="assistant", content=assistant_answer, timestamp=now)
            )
            if len(session.conversation_history) > self._max_chat_history:
                session.conversation_history = session.conversation_history[
                    -self._max_chat_history :
                ]
            session.last_activity_at = now

    def delete_session(self, session_id: str) -> None:
        """Delete a session and all associated resume data and chat history."""
        normalized_id = self._ensure_valid_uuid4(session_id)
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)

            if normalized_id not in self._sessions:
                raise SessionNotFoundError()
            del self._sessions[normalized_id]

    def active_session_count(self) -> int:
        """Purge expired sessions and return the current active session count."""
        with self._lock:
            now = self._now()
            self._cleanup_expired_locked(now)
            return len(self._sessions)
