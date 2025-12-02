"""
Progress Evaluator Agent - Tracks improvement and adjusts difficulty
Uses memory to store and analyze student performance over time.
"""

import os
from datetime import datetime
from typing import Any, Dict, List
from agents.base_agent import BaseAgent

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class ProgressEvaluatorAgent(BaseAgent):
    """
    Agent that evaluates student progress and adjusts learning parameters.
    Integrates with memory bank to track long-term improvement.
    """
    
    def __init__(self):
        super().__init__(
            name="ProgressEvaluatorAgent",
            description="Evaluates progress and adjusts difficulty using memory"
        )
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    def _call_gemini(self, prompt: str) -> str:
        """Make a call to Gemini API"""
        if not self.client:
            return ""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.5,
                    max_output_tokens=1000
                )
            )
            return response.text or ""
        except Exception as e:
            return ""
    
    def calculate_metrics(self, quiz_results: List[Dict]) -> Dict[str, Any]:
        """Calculate various performance metrics"""
        if not quiz_results:
            return {
                "total_quizzes": 0,
                "average_score": 0.0,
                "improvement_rate": 0.0,
                "by_type": {},
                "by_difficulty": {}
            }
        
        total_score = 0
        by_type = {}
        by_difficulty = {}
        
        for result in quiz_results:
            score = result.get("score", 0)
            q_type = result.get("type", "unknown")
            difficulty = result.get("difficulty", "medium")
            
            total_score += score
            
            if q_type not in by_type:
                by_type[q_type] = {"total": 0, "correct": 0}
            by_type[q_type]["total"] += 1
            by_type[q_type]["correct"] += score
            
            if difficulty not in by_difficulty:
                by_difficulty[difficulty] = {"total": 0, "correct": 0}
            by_difficulty[difficulty]["total"] += 1
            by_difficulty[difficulty]["correct"] += score
        
        for key in by_type:
            if by_type[key]["total"] > 0:
                by_type[key]["accuracy"] = by_type[key]["correct"] / by_type[key]["total"]
        
        for key in by_difficulty:
            if by_difficulty[key]["total"] > 0:
                by_difficulty[key]["accuracy"] = by_difficulty[key]["correct"] / by_difficulty[key]["total"]
        
        recent_results = quiz_results[-10:] if len(quiz_results) >= 10 else quiz_results
        older_results = quiz_results[:-10] if len(quiz_results) > 10 else []
        
        recent_avg = sum(r.get("score", 0) for r in recent_results) / len(recent_results) if recent_results else 0
        older_avg = sum(r.get("score", 0) for r in older_results) / len(older_results) if older_results else recent_avg
        
        improvement_rate = recent_avg - older_avg
        
        return {
            "total_quizzes": len(quiz_results),
            "average_score": total_score / len(quiz_results),
            "recent_average": recent_avg,
            "improvement_rate": improvement_rate,
            "by_type": by_type,
            "by_difficulty": by_difficulty
        }
    
    def identify_weak_topics(self, topic_scores: Dict[str, List[float]]) -> List[str]:
        """Identify topics where the student is struggling"""
        weak_topics = []
        
        for topic, scores in topic_scores.items():
            if not scores:
                continue
            
            recent_scores = scores[-5:] if len(scores) >= 5 else scores
            avg_score = sum(recent_scores) / len(recent_scores)
            
            if avg_score < 0.6:
                weak_topics.append({
                    "topic": topic,
                    "average_score": avg_score,
                    "attempts": len(scores)
                })
        
        weak_topics.sort(key=lambda x: x["average_score"])
        
        return [t["topic"] for t in weak_topics[:5]]
    
    def identify_strong_topics(self, topic_scores: Dict[str, List[float]]) -> List[str]:
        """Identify topics where the student excels"""
        strong_topics = []
        
        for topic, scores in topic_scores.items():
            if not scores or len(scores) < 2:
                continue
            
            recent_scores = scores[-5:] if len(scores) >= 5 else scores
            avg_score = sum(recent_scores) / len(recent_scores)
            
            if avg_score >= 0.8:
                strong_topics.append({
                    "topic": topic,
                    "average_score": avg_score,
                    "attempts": len(scores)
                })
        
        strong_topics.sort(key=lambda x: -x["average_score"])
        
        return [t["topic"] for t in strong_topics[:5]]
    
    def calculate_mastery_levels(self, topic_scores: Dict[str, List[float]]) -> Dict[str, int]:
        """Calculate mastery level (0-5) for each topic"""
        mastery = {}
        
        for topic, scores in topic_scores.items():
            if not scores:
                mastery[topic] = 0
                continue
            
            recent_scores = scores[-5:] if len(scores) >= 5 else scores
            avg = sum(recent_scores) / len(recent_scores)
            consistency = 1 - (max(recent_scores) - min(recent_scores)) if len(recent_scores) > 1 else 0.5
            
            if avg >= 0.9 and consistency >= 0.8 and len(scores) >= 3:
                mastery[topic] = 5
            elif avg >= 0.8 and len(scores) >= 2:
                mastery[topic] = 4
            elif avg >= 0.7:
                mastery[topic] = 3
            elif avg >= 0.6:
                mastery[topic] = 2
            elif avg >= 0.4:
                mastery[topic] = 1
            else:
                mastery[topic] = 0
        
        return mastery
    
    def generate_progress_report(self, metrics: Dict, weak_topics: List[str], 
                                  strong_topics: List[str]) -> str:
        """Generate a natural language progress report"""
        prompt = f"""Generate a brief, encouraging progress report for a student based on this data:

Average Score: {metrics.get('average_score', 0) * 100:.1f}%
Recent Average: {metrics.get('recent_average', 0) * 100:.1f}%
Improvement Rate: {metrics.get('improvement_rate', 0) * 100:+.1f}%
Total Quizzes: {metrics.get('total_quizzes', 0)}

Strong Topics: {', '.join(strong_topics) if strong_topics else 'Building foundation'}
Weak Topics: {', '.join(weak_topics) if weak_topics else 'None identified yet'}

Performance by Type:
{metrics.get('by_type', {})}

Write 3-4 sentences that are encouraging but honest about areas for improvement."""

        response = self._call_gemini(prompt)
        
        if response:
            return response
        
        return self._generate_default_report(metrics, weak_topics, strong_topics)
    
    def _generate_default_report(self, metrics: Dict, weak_topics: List[str], 
                                  strong_topics: List[str]) -> str:
        """Generate default progress report when API is unavailable"""
        avg_score = metrics.get('average_score', 0)
        improvement = metrics.get('improvement_rate', 0)
        total = metrics.get('total_quizzes', 0)
        
        if total == 0:
            return "Welcome! Start your first quiz to begin tracking your progress. Your learning journey begins now!"
        
        report_parts = []
        
        if avg_score >= 0.8:
            report_parts.append(f"Excellent work! You're scoring {avg_score*100:.0f}% on average.")
        elif avg_score >= 0.6:
            report_parts.append(f"Good progress! Your average score is {avg_score*100:.0f}%.")
        else:
            report_parts.append(f"Keep practicing! Your current average is {avg_score*100:.0f}%.")
        
        if improvement > 0.05:
            report_parts.append(f"Great news - you're improving by {improvement*100:.1f}% compared to earlier attempts!")
        elif improvement < -0.05:
            report_parts.append("Recent scores show some challenges. Consider reviewing foundational concepts.")
        
        if strong_topics:
            report_parts.append(f"You're excelling in: {', '.join(strong_topics[:2])}.")
        
        if weak_topics:
            report_parts.append(f"Focus more on: {', '.join(weak_topics[:2])}.")
        
        return " ".join(report_parts)
    
    def recommend_next_difficulty(self, metrics: Dict, current_difficulty: str) -> str:
        """Recommend the next difficulty level"""
        avg_score = metrics.get("average_score", 0.5)
        recent_avg = metrics.get("recent_average", avg_score)
        improvement = metrics.get("improvement_rate", 0)
        
        if recent_avg >= 0.85 and improvement >= 0:
            if current_difficulty == "easy":
                return "medium"
            elif current_difficulty == "medium":
                return "hard"
            return "hard"
        elif recent_avg <= 0.5 or improvement < -0.1:
            if current_difficulty == "hard":
                return "medium"
            elif current_difficulty == "medium":
                return "easy"
            return "easy"
        
        return current_difficulty
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute progress evaluation.
        
        Input: {
            "quiz_results": List[Dict],
            "topic_scores": Dict[str, List[float]],
            "current_difficulty": str,
            "session_data": Dict
        }
        Output: {
            "metrics": Dict,
            "weak_topics": List[str],
            "strong_topics": List[str],
            "mastery_levels": Dict[str, int],
            "recommended_difficulty": str,
            "progress_report": str
        }
        """
        trace = self.get_latest_trace()
        
        quiz_results = input_data.get("quiz_results", [])
        topic_scores = input_data.get("topic_scores", {})
        current_difficulty = input_data.get("current_difficulty", "medium")
        
        if trace:
            trace.add_step("calculate_metrics", "Calculating performance metrics")
        metrics = self.calculate_metrics(quiz_results)
        
        if trace:
            trace.add_step("identify_topics", "Identifying weak and strong topics")
        weak_topics = self.identify_weak_topics(topic_scores)
        strong_topics = self.identify_strong_topics(topic_scores)
        
        if trace:
            trace.add_step("calculate_mastery", "Calculating mastery levels")
        mastery_levels = self.calculate_mastery_levels(topic_scores)
        
        if trace:
            trace.add_step("recommend_difficulty", "Determining optimal difficulty")
        recommended_difficulty = self.recommend_next_difficulty(metrics, current_difficulty)
        
        if trace:
            trace.add_step("generate_report", "Generating progress report")
        progress_report = self.generate_progress_report(metrics, weak_topics, strong_topics)
        
        return {
            "metrics": metrics,
            "weak_topics": weak_topics,
            "strong_topics": strong_topics,
            "mastery_levels": mastery_levels,
            "recommended_difficulty": recommended_difficulty,
            "progress_report": progress_report,
            "status": "success"
        }
