from dataclasses import dataclass, field
from threading import RLock
from uuid import uuid4


@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: str


@dataclass
class ConversationSession:
    user_id: str
    role: str
    messages: list[dict] = field(default_factory=list)


class SessionManager:

    def __init__(self):
        self._sessions = {}
        self._lock = RLock()

    def create_session(self, user: UserContext) -> str:

        if not user.user_id:
            raise PermissionError("User identity required")

        if user.role not in {
            "claims_officer",
            "claims_reviewer"
        }:
            raise PermissionError("Invalid user role")

        session_id = str(uuid4())

        with self._lock:
            self._sessions[session_id] = ConversationSession(
                user_id=user.user_id,
                role=user.role
            )

        return session_id

    def get_session(
        self,
        session_id: str,
        user: UserContext
    ) -> ConversationSession:

        with self._lock:
            session = self._sessions.get(session_id)

            if session is None:
                raise KeyError("Session not found")

            if session.user_id != user.user_id:
                raise PermissionError("Session access denied")

            if session.role != user.role:
                raise PermissionError("Session role mismatch")

            return ConversationSession(
                user_id=session.user_id,
                role=session.role,
                messages=[message.copy() for message in session.messages]
            )

    def add_message(
        self,
        session_id: str,
        user: UserContext,
        role: str,
        content: str
    ):

        if role not in {"user", "assistant"}:
            raise ValueError("Invalid message role")

        with self._lock:
            session = self._sessions.get(session_id)

            if session is None:
                raise KeyError("Session not found")

            if session.user_id != user.user_id:
                raise PermissionError("Session access denied")

            if session.role != user.role:
                raise PermissionError("Session role mismatch")

            session.messages.append({
                "role": role,
                "content": content
            })


session_manager = SessionManager()