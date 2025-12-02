"""
Memory Bank - Long-term storage for student progress and learning data
"""

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class StudentProfile:
    """Student learning profile with history"""
    student_id: str
    created_at: datetime
    
    topic_scores: Dict[str, List[float]] = field(default_factory=dict)
    
    weak_topics: List[str] = field(default_factory=list)
    strong_topics: List[str] = field(default_factory=list)
    
    quiz_history: List[Dict] = field(default_factory=list)
    
    revision_history: Dict[str, List[str]] = field(default_factory=dict)
    
    last_reviewed: Dict[str, str] = field(default_factory=dict)
    
    preferences: Dict[str, Any] = field(default_factory=dict)
    
    mastery_levels: Dict[str, int] = field(default_factory=dict)
    
    def add_quiz_score(self, topic: str, score: float):
        """Record a quiz score for a topic"""
        if topic not in self.topic_scores:
            self.topic_scores[topic] = []
        self.topic_scores[topic].append(score)
        self._update_topic_classification()
        self._update_mastery(topic)
    
    def _update_topic_classification(self):
        """Update weak/strong topic lists based on scores"""
        self.weak_topics = []
        self.strong_topics = []
        
        for topic, scores in self.topic_scores.items():
            if not scores:
                continue
            recent = scores[-5:] if len(scores) >= 5 else scores
            avg = sum(recent) / len(recent)
            
            if avg < 0.6:
                self.weak_topics.append(topic)
            elif avg >= 0.8:
                self.strong_topics.append(topic)
    
    def _update_mastery(self, topic: str):
        """Update mastery level for a topic"""
        scores = self.topic_scores.get(topic, [])
        if not scores:
            self.mastery_levels[topic] = 0
            return
        
        recent = scores[-5:] if len(scores) >= 5 else scores
        avg = sum(recent) / len(recent)
        consistency = 1 - (max(recent) - min(recent)) if len(recent) > 1 else 0.5
        
        if avg >= 0.9 and consistency >= 0.8 and len(scores) >= 3:
            self.mastery_levels[topic] = 5
        elif avg >= 0.8 and len(scores) >= 2:
            self.mastery_levels[topic] = 4
        elif avg >= 0.7:
            self.mastery_levels[topic] = 3
        elif avg >= 0.6:
            self.mastery_levels[topic] = 2
        elif avg >= 0.4:
            self.mastery_levels[topic] = 1
        else:
            self.mastery_levels[topic] = 0
    
    def record_review(self, topic: str):
        """Record that a topic was reviewed"""
        self.last_reviewed[topic] = datetime.now().isoformat()
        
        date_str = datetime.now().strftime("%Y-%m-%d")
        if date_str not in self.revision_history:
            self.revision_history[date_str] = []
        if topic not in self.revision_history[date_str]:
            self.revision_history[date_str].append(topic)
    
    def get_topics_due_for_review(self) -> List[str]:
        """Get topics that need review based on spaced repetition"""
        intervals = {0: 1, 1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
        due_topics = []
        now = datetime.now()
        
        for topic in self.topic_scores.keys():
            mastery = self.mastery_levels.get(topic, 0)
            interval_days = intervals.get(mastery, 1)
            
            last_review_str = self.last_reviewed.get(topic)
            if last_review_str:
                last_review = datetime.fromisoformat(last_review_str)
                next_review = last_review + timedelta(days=interval_days)
                if now >= next_review:
                    due_topics.append(topic)
            else:
                due_topics.append(topic)
        
        return due_topics
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get overall performance summary"""
        all_scores = []
        for scores in self.topic_scores.values():
            all_scores.extend(scores)
        
        return {
            "total_topics": len(self.topic_scores),
            "weak_topics_count": len(self.weak_topics),
            "strong_topics_count": len(self.strong_topics),
            "total_quizzes": len(self.quiz_history),
            "overall_average": sum(all_scores) / len(all_scores) if all_scores else 0,
            "topics_due_review": len(self.get_topics_due_for_review())
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert profile to dictionary"""
        return {
            "student_id": self.student_id,
            "created_at": self.created_at.isoformat(),
            "topic_scores": self.topic_scores,
            "weak_topics": self.weak_topics,
            "strong_topics": self.strong_topics,
            "quiz_history": self.quiz_history[-100:],
            "revision_history": self.revision_history,
            "last_reviewed": self.last_reviewed,
            "preferences": self.preferences,
            "mastery_levels": self.mastery_levels
        }


class MemoryBank:
    """
    Long-term memory storage for the Smart Study Mentor.
    Stores student profiles, learning history, and progress data.
    """
    
    def __init__(self):
        self.students: Dict[str, StudentProfile] = {}
        self.documents: Dict[str, Dict] = {}
        self.concept_database: Dict[str, List[Dict]] = {}
        self.quiz_templates: Dict[str, List[Dict]] = {}
    
    def get_or_create_student(self, student_id: str = "default") -> StudentProfile:
        """
        Get existing student profile or create new one.
        
        Args:
            student_id: Student identifier
            
        Returns:
            StudentProfile object
        """
        if student_id not in self.students:
            self.students[student_id] = StudentProfile(
                student_id=student_id,
                created_at=datetime.now()
            )
        return self.students[student_id]
    
    def record_quiz_result(self, student_id: str, result: Dict):
        """
        Record a quiz result for a student.
        
        Args:
            student_id: Student identifier
            result: Quiz result with topic, score, etc.
        """
        student = self.get_or_create_student(student_id)
        
        topic = result.get("concept", result.get("topic", "General"))
        score = result.get("score", 0)
        
        student.add_quiz_score(topic, score)
        
        result["timestamp"] = datetime.now().isoformat()
        student.quiz_history.append(result)
    
    def get_student_performance(self, student_id: str) -> Dict[str, Any]:
        """
        Get comprehensive performance data for a student.
        
        Args:
            student_id: Student identifier
            
        Returns:
            Performance data dictionary
        """
        student = self.get_or_create_student(student_id)
        
        return {
            "topic_scores": student.topic_scores,
            "weak_topics": student.weak_topics,
            "strong_topics": student.strong_topics,
            "mastery_levels": student.mastery_levels,
            "average_score": student.get_performance_summary()["overall_average"],
            "total_quizzes": len(student.quiz_history),
            "topic_mastery": student.mastery_levels,
            "topics_due_review": student.get_topics_due_for_review()
        }
    
    def store_document(self, doc_id: str, doc_data: Dict):
        """
        Store processed document data.
        
        Args:
            doc_id: Document identifier
            doc_data: Document data (concepts, summary, etc.)
        """
        doc_data["stored_at"] = datetime.now().isoformat()
        self.documents[doc_id] = doc_data
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """
        Retrieve stored document data.
        
        Args:
            doc_id: Document identifier
            
        Returns:
            Document data or None
        """
        return self.documents.get(doc_id)
    
    def store_concepts(self, doc_id: str, concepts: List[Dict]):
        """
        Store extracted concepts.
        
        Args:
            doc_id: Source document identifier
            concepts: List of concept dictionaries
        """
        self.concept_database[doc_id] = concepts
    
    def get_all_concepts(self) -> List[Dict]:
        """Get all stored concepts across documents"""
        all_concepts = []
        for concepts in self.concept_database.values():
            all_concepts.extend(concepts)
        return all_concepts
    
    def store_quiz_template(self, doc_id: str, quiz: Dict):
        """
        Store a quiz template for reuse.
        
        Args:
            doc_id: Source document identifier
            quiz: Quiz data
        """
        if doc_id not in self.quiz_templates:
            self.quiz_templates[doc_id] = []
        self.quiz_templates[doc_id].append(quiz)
    
    def get_quiz_templates(self, doc_id: Optional[str] = None) -> List[Dict]:
        """
        Get stored quiz templates.
        
        Args:
            doc_id: Optional document filter
            
        Returns:
            List of quiz templates
        """
        if doc_id:
            return self.quiz_templates.get(doc_id, [])
        
        all_templates = []
        for templates in self.quiz_templates.values():
            all_templates.extend(templates)
        return all_templates
    
    def get_study_recommendations(self, student_id: str) -> List[str]:
        """
        Get personalized study recommendations.
        
        Args:
            student_id: Student identifier
            
        Returns:
            List of recommendations
        """
        student = self.get_or_create_student(student_id)
        recommendations = []
        
        if student.weak_topics:
            recommendations.append(
                f"Focus on strengthening: {', '.join(student.weak_topics[:3])}"
            )
        
        due_topics = student.get_topics_due_for_review()
        if due_topics:
            recommendations.append(
                f"Review these topics today: {', '.join(due_topics[:3])}"
            )
        
        summary = student.get_performance_summary()
        avg = summary["overall_average"]
        
        if avg < 0.6:
            recommendations.append("Review fundamentals before moving to advanced topics")
        elif avg < 0.8:
            recommendations.append("Good progress! Try more application-based questions")
        else:
            recommendations.append("Excellent! Challenge yourself with analytical problems")
        
        recommendations.append("Use active recall: test yourself before reviewing notes")
        
        return recommendations[:5]
    
    def export_data(self, student_id: str) -> Dict[str, Any]:
        """
        Export all data for a student.
        
        Args:
            student_id: Student identifier
            
        Returns:
            Complete data export
        """
        student = self.get_or_create_student(student_id)
        
        return {
            "student_profile": student.to_dict(),
            "documents_studied": list(self.documents.keys()),
            "concepts_learned": self.get_all_concepts(),
            "recommendations": self.get_study_recommendations(student_id),
            "exported_at": datetime.now().isoformat()
        }
    
    def get_learning_streak(self, student_id: str) -> int:
        """
        Calculate current learning streak in days.
        
        Args:
            student_id: Student identifier
            
        Returns:
            Number of consecutive days with activity
        """
        student = self.get_or_create_student(student_id)
        
        if not student.revision_history:
            return 0
        
        dates = sorted(student.revision_history.keys(), reverse=True)
        today = datetime.now().strftime("%Y-%m-%d")
        
        if dates[0] != today:
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            if dates[0] != yesterday:
                return 0
        
        streak = 1
        for i in range(len(dates) - 1):
            current = datetime.strptime(dates[i], "%Y-%m-%d")
            prev = datetime.strptime(dates[i + 1], "%Y-%m-%d")
            if (current - prev).days == 1:
                streak += 1
            else:
                break
        
        return streak
