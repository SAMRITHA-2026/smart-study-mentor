"""
Session Service - Manages user sessions for the learning platform
"""

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class Session:
    """Represents a user learning session"""
    session_id: str
    user_id: str
    created_at: datetime
    last_activity: datetime
    data: Dict[str, Any] = field(default_factory=dict)
    quiz_results: List[Dict] = field(default_factory=list)
    documents_processed: List[str] = field(default_factory=list)
    current_difficulty: str = "medium"
    
    def update_activity(self):
        """Update last activity timestamp"""
        self.last_activity = datetime.now()
    
    def add_quiz_result(self, result: Dict):
        """Add a quiz result to the session"""
        result["timestamp"] = datetime.now().isoformat()
        self.quiz_results.append(result)
        self.update_activity()
    
    def add_document(self, doc_name: str):
        """Record a processed document"""
        if doc_name not in self.documents_processed:
            self.documents_processed.append(doc_name)
        self.update_activity()
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get session statistics"""
        total_questions = len(self.quiz_results)
        correct_answers = sum(1 for r in self.quiz_results if r.get("is_correct", False))
        
        return {
            "session_id": self.session_id,
            "duration_minutes": (self.last_activity - self.created_at).seconds // 60,
            "total_questions": total_questions,
            "correct_answers": correct_answers,
            "accuracy": correct_answers / total_questions if total_questions > 0 else 0,
            "documents_count": len(self.documents_processed),
            "current_difficulty": self.current_difficulty
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary"""
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "data": self.data,
            "quiz_results": self.quiz_results,
            "documents_processed": self.documents_processed,
            "current_difficulty": self.current_difficulty
        }


class InMemorySessionService:
    """
    In-memory session management service.
    Maintains active sessions and provides session operations.
    """
    
    def __init__(self, session_timeout_minutes: int = 60):
        self.sessions: Dict[str, Session] = {}
        self.user_sessions: Dict[str, List[str]] = {}
        self.session_timeout = timedelta(minutes=session_timeout_minutes)
    
    def create_session(self, user_id: str = "default") -> Session:
        """
        Create a new session.
        
        Args:
            user_id: User identifier
            
        Returns:
            New Session object
        """
        session_id = str(uuid.uuid4())
        now = datetime.now()
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            created_at=now,
            last_activity=now
        )
        
        self.sessions[session_id] = session
        
        if user_id not in self.user_sessions:
            self.user_sessions[user_id] = []
        self.user_sessions[user_id].append(session_id)
        
        return session
    
    def get_session(self, session_id: str) -> Optional[Session]:
        """
        Get a session by ID.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session object or None
        """
        session = self.sessions.get(session_id)
        
        if session:
            if datetime.now() - session.last_activity > self.session_timeout:
                self.end_session(session_id)
                return None
            session.update_activity()
        
        return session
    
    def get_or_create_session(self, session_id: Optional[str] = None, 
                               user_id: str = "default") -> Session:
        """
        Get existing session or create new one.
        
        Args:
            session_id: Optional session ID to retrieve
            user_id: User identifier for new session
            
        Returns:
            Session object
        """
        if session_id:
            session = self.get_session(session_id)
            if session:
                return session
        
        return self.create_session(user_id)
    
    def update_session(self, session_id: str, data: Dict[str, Any]) -> bool:
        """
        Update session data.
        
        Args:
            session_id: Session identifier
            data: Data to merge into session
            
        Returns:
            True if successful
        """
        session = self.get_session(session_id)
        if session:
            session.data.update(data)
            session.update_activity()
            return True
        return False
    
    def add_quiz_result(self, session_id: str, result: Dict) -> bool:
        """
        Add a quiz result to session.
        
        Args:
            session_id: Session identifier
            result: Quiz result dictionary
            
        Returns:
            True if successful
        """
        session = self.get_session(session_id)
        if session:
            session.add_quiz_result(result)
            return True
        return False
    
    def get_user_sessions(self, user_id: str) -> List[Session]:
        """
        Get all sessions for a user.
        
        Args:
            user_id: User identifier
            
        Returns:
            List of Session objects
        """
        session_ids = self.user_sessions.get(user_id, [])
        return [self.sessions[sid] for sid in session_ids if sid in self.sessions]
    
    def get_user_history(self, user_id: str) -> Dict[str, Any]:
        """
        Get aggregated history for a user.
        
        Args:
            user_id: User identifier
            
        Returns:
            Aggregated user history
        """
        sessions = self.get_user_sessions(user_id)
        
        all_quiz_results = []
        all_documents = set()
        total_time = 0
        
        for session in sessions:
            all_quiz_results.extend(session.quiz_results)
            all_documents.update(session.documents_processed)
            total_time += (session.last_activity - session.created_at).seconds
        
        total_questions = len(all_quiz_results)
        correct_answers = sum(1 for r in all_quiz_results if r.get("is_correct", False))
        
        return {
            "user_id": user_id,
            "total_sessions": len(sessions),
            "total_time_minutes": total_time // 60,
            "total_questions": total_questions,
            "correct_answers": correct_answers,
            "overall_accuracy": correct_answers / total_questions if total_questions > 0 else 0,
            "documents_studied": list(all_documents),
            "quiz_history": all_quiz_results[-50:]
        }
    
    def end_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        End a session and return final stats.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Session statistics or None
        """
        session = self.sessions.pop(session_id, None)
        if session:
            if session.user_id in self.user_sessions:
                self.user_sessions[session.user_id] = [
                    sid for sid in self.user_sessions[session.user_id] 
                    if sid != session_id
                ]
            return session.get_session_stats()
        return None
    
    def cleanup_expired_sessions(self):
        """Remove expired sessions"""
        now = datetime.now()
        expired = [
            sid for sid, session in self.sessions.items()
            if now - session.last_activity > self.session_timeout
        ]
        for sid in expired:
            self.end_session(sid)
    
    def get_active_session_count(self) -> int:
        """Get count of active sessions"""
        self.cleanup_expired_sessions()
        return len(self.sessions)
