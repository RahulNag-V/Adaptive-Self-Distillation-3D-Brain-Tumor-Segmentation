"""Temporary, TTL-bound, user-and-case-isolated conversation memory."""

import time
import uuid
from dataclasses import dataclass, field
from threading import Lock
from typing import Dict, List, Optional


@dataclass
class ChatSession:
    session_id: str
    user_id: str
    case_id: Optional[str]
    created_at: float = field(default_factory=time.monotonic)
    last_active_at: float = field(default_factory=time.monotonic)
    history: List[Dict[str, str]] = field(default_factory=list)
    current_topic: Optional[str] = None
    last_user_question: Optional[str] = None
    last_topic_question: Optional[str] = None
    last_assistant_response: Optional[str] = None
    discussed_entities: List[str] = field(default_factory=list)
    current_language: str = "en"
    explanation_style: str = "auto"


class SessionStore:
    """In-memory session store with TTL expiration and cross-user/cross-case isolation."""

    def __init__(self, ttl_minutes: int = 30) -> None:
        self.ttl_seconds = ttl_minutes * 60
        self._sessions: Dict[str, ChatSession] = {}
        self._lock = Lock()

    def _purge_expired(self, now: float) -> None:
        expired = [
            sid
            for sid, sess in self._sessions.items()
            if (now - sess.last_active_at) > self.ttl_seconds
        ]
        for sid in expired:
            del self._sessions[sid]

    def get_or_create(
        self, session_id: Optional[str], user_id: str, case_id: Optional[str]
    ) -> ChatSession:
        """Return an existing authorized session, or create a fresh one if user/case changed."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired(now)
            if session_id and session_id in self._sessions:
                existing = self._sessions[session_id]
                # Enforce strict user isolation
                if existing.user_id != user_id:
                    new_id = str(uuid.uuid4())
                    sess = ChatSession(session_id=new_id, user_id=user_id, case_id=case_id)
                    self._sessions[new_id] = sess
                    return sess
                # Automatically clear previous patient context if active case changes
                if existing.case_id != case_id:
                    existing.case_id = case_id
                    existing.history.clear()
                    existing.last_user_question = None
                    existing.last_topic_question = None
                    existing.last_assistant_response = None
                    existing.discussed_entities.clear()
                    if existing.current_topic == "patient_report":
                        existing.current_topic = None
                existing.last_active_at = now
                return existing

            new_id = session_id or str(uuid.uuid4())
            sess = ChatSession(session_id=new_id, user_id=user_id, case_id=case_id)
            self._sessions[new_id] = sess
            return sess

    def append_turn(self, session_id: str, user_id: str, role: str, content: str) -> None:
        now = time.monotonic()
        with self._lock:
            sess = self._sessions.get(session_id)
            if not sess or sess.user_id != user_id:
                return
            sess.history.append({"role": role, "content": content})
            if role == "user":
                sess.last_user_question = content
            elif role == "assistant":
                sess.last_assistant_response = content
            # Keep bounded session history
            if len(sess.history) > 20:
                sess.history = sess.history[-20:]
            sess.last_active_at = now

    def update_context(
        self,
        session_id: str,
        user_id: str,
        topic: Optional[str] = None,
        topic_question: Optional[str] = None,
        entities: Optional[List[str]] = None,
        language: Optional[str] = None,
        explanation_style: Optional[str] = None,
    ) -> None:
        with self._lock:
            sess = self._sessions.get(session_id)
            if not sess or sess.user_id != user_id:
                return
            if topic is not None:
                sess.current_topic = topic
            if topic_question is not None:
                sess.last_topic_question = topic_question
            if entities:
                for ent in entities:
                    if ent not in sess.discussed_entities:
                        sess.discussed_entities.append(ent)
                if len(sess.discussed_entities) > 10:
                    sess.discussed_entities = sess.discussed_entities[-10:]
            if language is not None:
                sess.current_language = language
            if explanation_style is not None:
                sess.explanation_style = explanation_style
            sess.last_active_at = time.monotonic()

    def reset_session(self, session_id: str, user_id: str, case_id: Optional[str] = None) -> None:
        with self._lock:
            sess = self._sessions.get(session_id)
            if sess and sess.user_id == user_id:
                sess.history.clear()
                sess.current_topic = None
                sess.last_user_question = None
                sess.last_topic_question = None
                sess.last_assistant_response = None
                sess.discussed_entities.clear()
                if case_id is not None:
                    sess.case_id = case_id or None
                sess.last_active_at = time.monotonic()

    def clear_user_sessions(self, user_id: str) -> int:
        """Clear all temporary sessions for a user (e.g., on sign-out)."""
        with self._lock:
            to_delete = [sid for sid, s in self._sessions.items() if s.user_id == user_id]
            for sid in to_delete:
                del self._sessions[sid]
            return len(to_delete)
