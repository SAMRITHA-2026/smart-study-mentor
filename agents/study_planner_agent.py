"""
Study Planner Agent - Loop agent for creating personalized study schedules
Uses spaced repetition and adapts difficulty based on performance.
"""

import json
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple
from agents.base_agent import LoopAgent

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class StudyPlannerAgent(LoopAgent):
    """
    Loop agent that creates and refines personalized study plans.
    Supports pause/resume and iteratively improves plans based on progress.
    """
    
    def __init__(self):
        super().__init__(
            name="StudyPlannerAgent",
            description="Creates personalized revision schedules with spaced repetition",
            max_iterations=5
        )
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
        
        self.spaced_repetition_intervals = [1, 3, 7, 14, 30]
    
    def _call_gemini(self, prompt: str, system_instruction: str = "") -> str:
        """Make a call to Gemini API"""
        if not self.client:
            return ""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction if system_instruction else None,
                    temperature=0.7,
                    max_output_tokens=2000
                )
            )
            return response.text or ""
        except Exception as e:
            return ""
    
    def calculate_topic_priority(self, topic: str, performance_data: Dict) -> float:
        """Calculate priority score for a topic based on performance"""
        topic_scores = performance_data.get("topic_scores", {})
        weak_topics = performance_data.get("weak_topics", [])
        
        score = topic_scores.get(topic, 0.5)
        
        priority = 1.0 - score
        
        if topic in weak_topics:
            priority += 0.3
        
        return min(priority, 1.0)
    
    def apply_spaced_repetition(self, topics: List[Dict], last_reviewed: Dict) -> List[Dict]:
        """Apply spaced repetition algorithm to determine review schedule"""
        today = datetime.now()
        scheduled_topics = []
        
        for topic in topics:
            topic_name = topic.get("name", "")
            mastery_level = topic.get("mastery", 0)
            
            interval_index = min(mastery_level, len(self.spaced_repetition_intervals) - 1)
            interval_days = self.spaced_repetition_intervals[interval_index]
            
            last_review = last_reviewed.get(topic_name)
            if last_review:
                last_review_date = datetime.fromisoformat(last_review)
                next_review = last_review_date + timedelta(days=interval_days)
            else:
                next_review = today
            
            scheduled_topics.append({
                "topic": topic_name,
                "priority": topic.get("priority", 0.5),
                "mastery_level": mastery_level,
                "next_review": next_review.isoformat(),
                "days_until_review": (next_review - today).days,
                "interval_days": interval_days
            })
        
        scheduled_topics.sort(key=lambda x: (x["days_until_review"], -x["priority"]))
        
        return scheduled_topics
    
    def generate_daily_schedule(self, topics: List[Dict], study_hours: float = 2.0) -> List[Dict]:
        """Generate a daily study schedule"""
        minutes_available = int(study_hours * 60)
        schedule = []
        
        priority_topics = [t for t in topics if t.get("days_until_review", 0) <= 0]
        
        time_per_topic = minutes_available // max(len(priority_topics), 1)
        time_per_topic = max(15, min(time_per_topic, 45))
        
        current_time = 0
        for topic in priority_topics:
            if current_time >= minutes_available:
                break
            
            session_length = time_per_topic
            if topic.get("priority", 0) > 0.7:
                session_length = min(session_length + 10, 60)
            
            schedule.append({
                "topic": topic.get("topic", ""),
                "duration_minutes": session_length,
                "start_offset": current_time,
                "activity": self._get_activity_for_mastery(topic.get("mastery_level", 0)),
                "priority": topic.get("priority", 0.5)
            })
            
            current_time += session_length
        
        return schedule
    
    def _get_activity_for_mastery(self, mastery_level: int) -> str:
        """Determine activity type based on mastery level"""
        activities = {
            0: "Initial Learning - Read concepts and take notes",
            1: "Active Recall - Practice with flashcards",
            2: "Application - Solve practice problems",
            3: "Deep Review - Work on analytical questions",
            4: "Mastery Check - Take practice tests",
            5: "Maintenance - Quick review only"
        }
        return activities.get(min(mastery_level, 5), activities[0])
    
    def create_weekly_plan(self, topics: List[Dict], performance_data: Dict) -> Dict:
        """Create a week-long study plan"""
        today = datetime.now()
        weekly_plan = {}
        
        for day_offset in range(7):
            day = today + timedelta(days=day_offset)
            day_name = day.strftime("%A")
            day_date = day.strftime("%Y-%m-%d")
            
            day_topics = [t for t in topics if t.get("days_until_review", 0) <= day_offset]
            
            daily_schedule = self.generate_daily_schedule(day_topics)
            
            weekly_plan[day_date] = {
                "day_name": day_name,
                "schedule": daily_schedule,
                "total_minutes": sum(s.get("duration_minutes", 0) for s in daily_schedule),
                "topics_count": len(daily_schedule)
            }
        
        return weekly_plan
    
    def adjust_difficulty(self, current_difficulty: str, recent_performance: float) -> str:
        """Adjust difficulty based on recent performance"""
        if recent_performance >= 0.85:
            if current_difficulty == "easy":
                return "medium"
            elif current_difficulty == "medium":
                return "hard"
            return "hard"
        elif recent_performance <= 0.5:
            if current_difficulty == "hard":
                return "medium"
            elif current_difficulty == "medium":
                return "easy"
            return "easy"
        return current_difficulty
    
    def generate_ai_recommendations(self, performance_data: Dict) -> List[str]:
        """Generate AI-powered study recommendations"""
        weak_topics = performance_data.get("weak_topics", [])
        avg_score = performance_data.get("average_score", 0.5)
        total_quizzes = performance_data.get("total_quizzes", 0)
        
        prompt = f"""Based on this student performance data, provide 3-5 specific study recommendations:

Weak Topics: {', '.join(weak_topics) if weak_topics else 'None identified yet'}
Average Score: {avg_score * 100:.1f}%
Quizzes Completed: {total_quizzes}

Provide actionable, encouraging recommendations. Focus on improvement strategies.
Format as a numbered list."""

        response = self._call_gemini(prompt)
        
        if response:
            recommendations = []
            for line in response.split('\n'):
                line = line.strip()
                if line and (line[0].isdigit() or line.startswith('-')):
                    rec = line.lstrip('0123456789.-) ').strip()
                    if rec:
                        recommendations.append(rec)
            if recommendations:
                return recommendations[:5]
        
        return self._generate_default_recommendations(performance_data)
    
    def _generate_default_recommendations(self, performance_data: Dict) -> List[str]:
        """Generate default recommendations when API is unavailable"""
        recommendations = []
        
        weak_topics = performance_data.get("weak_topics", [])
        if weak_topics:
            recommendations.append(f"Focus on strengthening: {', '.join(weak_topics[:3])}")
        
        avg_score = performance_data.get("average_score", 0.5)
        if avg_score < 0.6:
            recommendations.append("Review fundamentals before moving to advanced topics")
        elif avg_score < 0.8:
            recommendations.append("Practice more application-based questions")
        else:
            recommendations.append("Challenge yourself with analytical problems")
        
        recommendations.append("Use active recall instead of passive reading")
        recommendations.append("Take short breaks every 25-30 minutes")
        recommendations.append("Review weak topics more frequently using spaced repetition")
        
        return recommendations[:5]
    
    def iterate(self, input_data: Dict[str, Any], iteration: int) -> Tuple[Dict[str, Any], bool]:
        """
        Single iteration of the planning loop.
        Each iteration refines the study plan based on new performance data.
        """
        trace = self.get_latest_trace()
        if trace:
            trace.add_step(f"plan_iteration_{iteration}", f"Refining study plan - iteration {iteration}")
        
        topics = input_data.get("topics", [])
        performance_data = input_data.get("performance_data", {})
        last_reviewed = input_data.get("last_reviewed", {})
        study_hours = input_data.get("study_hours_per_day", 2.0)
        
        topic_priorities = []
        for topic in topics:
            topic_name = topic.get("name", topic) if isinstance(topic, dict) else topic
            priority = self.calculate_topic_priority(topic_name, performance_data)
            topic_priorities.append({
                "name": topic_name,
                "priority": priority,
                "mastery": performance_data.get("topic_mastery", {}).get(topic_name, 0)
            })
        
        scheduled_topics = self.apply_spaced_repetition(topic_priorities, last_reviewed)
        
        daily_schedule = self.generate_daily_schedule(scheduled_topics, study_hours)
        
        weekly_plan = self.create_weekly_plan(scheduled_topics, performance_data)
        
        current_difficulty = input_data.get("current_difficulty", "medium")
        avg_score = performance_data.get("average_score", 0.5)
        new_difficulty = self.adjust_difficulty(current_difficulty, avg_score)
        
        recommendations = self.generate_ai_recommendations(performance_data)
        
        result = {
            "topics": topics,
            "performance_data": performance_data,
            "last_reviewed": last_reviewed,
            "study_hours_per_day": study_hours,
            "scheduled_topics": scheduled_topics,
            "daily_schedule": daily_schedule,
            "weekly_plan": weekly_plan,
            "recommended_difficulty": new_difficulty,
            "recommendations": recommendations,
            "iteration": iteration,
            "status": "success"
        }
        
        self.save_state(result)
        
        should_continue = iteration < 2 and avg_score < 0.9
        
        return result, should_continue
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the study planner.
        
        Input: {
            "topics": List[str or Dict],
            "performance_data": Dict,
            "last_reviewed": Dict,
            "study_hours_per_day": float,
            "deadline": str (optional)
        }
        Output: {
            "scheduled_topics": List[Dict],
            "daily_schedule": List[Dict],
            "weekly_plan": Dict,
            "recommended_difficulty": str,
            "recommendations": List[str]
        }
        """
        self.current_iteration = 0
        self.is_paused = False
        
        result = input_data
        should_continue = True
        
        trace = self.get_latest_trace()
        
        while self.current_iteration < self.max_iterations and not self.is_paused and should_continue:
            result, should_continue = self.iterate(result, self.current_iteration)
            self.current_iteration += 1
        
        return result
