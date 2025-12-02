"""
Quiz Tools - Evaluation and flashcard generation utilities
"""

import re
import os
from typing import Any, Dict, List, Optional

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class QuizEvaluator:
    """
    Tool for evaluating quiz answers and providing feedback.
    """
    
    def __init__(self):
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    def evaluate_mcq(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """
        Evaluate a multiple choice question answer.
        
        Args:
            question: Question dict with correct_answer
            user_answer: User's selected answer (A, B, C, or D)
            
        Returns:
            Evaluation result with score and feedback
        """
        correct = question.get("correct_answer", "").strip().upper()
        user_ans = user_answer.strip().upper()
        
        if user_ans and user_ans[0] in "ABCD":
            user_ans = user_ans[0]
        
        is_correct = user_ans == correct
        
        return {
            "is_correct": is_correct,
            "score": 1.0 if is_correct else 0.0,
            "user_answer": user_ans,
            "correct_answer": correct,
            "feedback": question.get("explanation", ""),
            "question_type": "mcq"
        }
    
    def evaluate_fill_blank(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """
        Evaluate a fill-in-the-blank answer.
        
        Args:
            question: Question dict with answer
            user_answer: User's answer text
            
        Returns:
            Evaluation result with score and feedback
        """
        correct = question.get("answer", "").strip().lower()
        user_ans = user_answer.strip().lower()
        
        exact_match = correct == user_ans
        partial_match = correct in user_ans or user_ans in correct
        
        word_overlap = len(set(correct.split()) & set(user_ans.split()))
        total_words = len(set(correct.split()))
        similarity = word_overlap / total_words if total_words > 0 else 0
        
        if exact_match:
            score = 1.0
            feedback = "Correct!"
        elif partial_match or similarity >= 0.8:
            score = 0.8
            feedback = f"Close! The exact answer is: {question.get('answer', '')}"
        elif similarity >= 0.5:
            score = 0.5
            feedback = f"Partially correct. Expected: {question.get('answer', '')}"
        else:
            score = 0.0
            feedback = f"Incorrect. The answer is: {question.get('answer', '')}"
        
        return {
            "is_correct": exact_match,
            "score": score,
            "user_answer": user_answer,
            "correct_answer": question.get("answer", ""),
            "feedback": feedback,
            "hint": question.get("hint", ""),
            "question_type": "fill_blank"
        }
    
    def evaluate_short_answer(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """
        Evaluate a short answer question using key points matching.
        
        Args:
            question: Question dict with key_points and sample_answer
            user_answer: User's answer text
            
        Returns:
            Evaluation result with score and feedback
        """
        key_points = question.get("key_points", [])
        sample_answer = question.get("sample_answer", "")
        
        if not user_answer.strip():
            return {
                "is_correct": False,
                "score": 0.0,
                "user_answer": user_answer,
                "sample_answer": sample_answer,
                "feedback": "No answer provided.",
                "question_type": "short_answer"
            }
        
        user_lower = user_answer.lower()
        matched_points = []
        
        for point in key_points:
            words = [w.lower() for w in point.split() if len(w) > 3]
            matches = sum(1 for w in words if w in user_lower)
            if matches >= len(words) * 0.5:
                matched_points.append(point)
        
        score = len(matched_points) / len(key_points) if key_points else 0.5
        
        length_factor = min(len(user_answer.split()) / 20, 1.0)
        score = score * 0.8 + length_factor * 0.2
        
        if score >= 0.8:
            feedback = "Excellent answer! You covered all key points."
        elif score >= 0.6:
            feedback = "Good answer. Consider including more details."
        elif score >= 0.4:
            feedback = "Partial answer. Review the key concepts again."
        else:
            feedback = "Needs improvement. Study the material and try again."
        
        return {
            "is_correct": score >= 0.6,
            "score": round(score, 2),
            "user_answer": user_answer,
            "sample_answer": sample_answer,
            "matched_points": matched_points,
            "total_points": len(key_points),
            "feedback": feedback,
            "question_type": "short_answer"
        }
    
    def evaluate_analytical(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """
        Evaluate an analytical/scenario question.
        Uses AI if available for deeper evaluation.
        
        Args:
            question: Question dict with evaluation_criteria
            user_answer: User's answer text
            
        Returns:
            Evaluation result with score and feedback
        """
        criteria = question.get("evaluation_criteria", [])
        sample_answer = question.get("sample_answer", "")
        
        if not user_answer.strip():
            return {
                "is_correct": False,
                "score": 0.0,
                "user_answer": user_answer,
                "sample_answer": sample_answer,
                "feedback": "No answer provided.",
                "question_type": "analytical"
            }
        
        if self.client and len(user_answer) > 20:
            return self._ai_evaluate_analytical(question, user_answer)
        
        user_lower = user_answer.lower()
        matched_criteria = []
        
        for criterion in criteria:
            words = [w.lower() for w in criterion.split() if len(w) > 3]
            matches = sum(1 for w in words if w in user_lower)
            if matches >= len(words) * 0.4:
                matched_criteria.append(criterion)
        
        base_score = len(matched_criteria) / len(criteria) if criteria else 0.5
        
        length_score = min(len(user_answer.split()) / 50, 1.0)
        depth_indicators = ['because', 'therefore', 'however', 'for example', 'specifically']
        depth_score = sum(1 for ind in depth_indicators if ind in user_lower) / len(depth_indicators)
        
        final_score = base_score * 0.6 + length_score * 0.2 + depth_score * 0.2
        
        if final_score >= 0.8:
            feedback = "Excellent analysis! Your answer demonstrates deep understanding."
        elif final_score >= 0.6:
            feedback = "Good analysis. Consider providing more specific examples."
        elif final_score >= 0.4:
            feedback = "Adequate response. Try to connect concepts more clearly."
        else:
            feedback = "Needs more depth. Review the concepts and practice critical thinking."
        
        return {
            "is_correct": final_score >= 0.6,
            "score": round(final_score, 2),
            "user_answer": user_answer,
            "sample_answer": sample_answer,
            "matched_criteria": matched_criteria,
            "total_criteria": len(criteria),
            "feedback": feedback,
            "question_type": "analytical"
        }
    
    def _ai_evaluate_analytical(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """Use AI to evaluate analytical answer"""
        try:
            prompt = f"""Evaluate this student's answer to an analytical question.

Question: {question.get('question', '')}

Expected criteria to meet:
{question.get('evaluation_criteria', [])}

Sample answer:
{question.get('sample_answer', '')}

Student's answer:
{user_answer}

Provide:
1. A score from 0.0 to 1.0
2. Specific feedback on what was good and what could be improved
3. Which criteria were met

Respond in format:
SCORE: [number]
FEEDBACK: [your feedback]
CRITERIA_MET: [list of met criteria]"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    max_output_tokens=500
                )
            )
            
            result_text = response.text or ""
            
            score = 0.5
            score_match = re.search(r'SCORE:\s*([\d.]+)', result_text)
            if score_match:
                score = float(score_match.group(1))
                score = max(0.0, min(1.0, score))
            
            feedback = "Analysis evaluated by AI."
            feedback_match = re.search(r'FEEDBACK:\s*(.+?)(?=CRITERIA_MET:|$)', result_text, re.DOTALL)
            if feedback_match:
                feedback = feedback_match.group(1).strip()
            
            return {
                "is_correct": score >= 0.6,
                "score": round(score, 2),
                "user_answer": user_answer,
                "sample_answer": question.get("sample_answer", ""),
                "feedback": feedback,
                "ai_evaluated": True,
                "question_type": "analytical"
            }
            
        except Exception as e:
            return self.evaluate_analytical.__wrapped__(self, question, user_answer)
    
    def evaluate_answer(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """
        Route to appropriate evaluation method based on question type.
        
        Args:
            question: Question dictionary
            user_answer: User's answer
            
        Returns:
            Evaluation result
        """
        q_type = question.get("type", "").lower()
        
        if q_type == "mcq":
            return self.evaluate_mcq(question, user_answer)
        elif q_type == "fill_blank":
            return self.evaluate_fill_blank(question, user_answer)
        elif q_type == "short_answer":
            return self.evaluate_short_answer(question, user_answer)
        elif q_type == "analytical":
            return self.evaluate_analytical(question, user_answer)
        else:
            return {
                "is_correct": False,
                "score": 0.0,
                "feedback": "Unknown question type",
                "question_type": q_type
            }


class FlashcardGenerator:
    """
    Tool for generating flashcards from concepts and content.
    """
    
    def __init__(self):
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    def generate_from_concepts(self, concepts: List[Dict]) -> List[Dict[str, str]]:
        """
        Generate flashcards from extracted concepts.
        
        Args:
            concepts: List of concept dictionaries
            
        Returns:
            List of flashcard dictionaries with front/back
        """
        flashcards = []
        
        for concept in concepts:
            name = concept.get("name", "")
            definition = concept.get("definition", "")
            importance = concept.get("importance", "important")
            
            if name and definition:
                flashcards.append({
                    "front": f"What is {name}?",
                    "back": definition,
                    "importance": importance,
                    "type": "definition"
                })
                
                flashcards.append({
                    "front": definition[:100] + "..." if len(definition) > 100 else definition,
                    "back": name,
                    "importance": importance,
                    "type": "reverse"
                })
        
        return flashcards
    
    def generate_from_text(self, text: str, num_cards: int = 10) -> List[Dict[str, str]]:
        """
        Generate flashcards from text content using AI.
        
        Args:
            text: Source text content
            num_cards: Number of flashcards to generate
            
        Returns:
            List of flashcard dictionaries
        """
        if not self.client:
            return self._generate_basic_flashcards(text, num_cards)
        
        try:
            prompt = f"""Create {num_cards} educational flashcards from this content.
Each flashcard should test understanding of key concepts.

Content:
{text[:3000]}

For each flashcard provide:
- front: The question or prompt
- back: The answer
- type: Either 'definition', 'fact', 'application', or 'comparison'

Respond as a JSON array:
[{{"front": "...", "back": "...", "type": "..."}}]"""

            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.7,
                    max_output_tokens=2000
                )
            )
            
            result_text = response.text or ""
            
            import json
            if "[" in result_text and "]" in result_text:
                json_str = result_text[result_text.find("["):result_text.rfind("]")+1]
                flashcards = json.loads(json_str)
                return flashcards
            
        except Exception as e:
            pass
        
        return self._generate_basic_flashcards(text, num_cards)
    
    def _generate_basic_flashcards(self, text: str, num_cards: int) -> List[Dict[str, str]]:
        """Generate basic flashcards without AI"""
        sentences = re.split(r'[.!?]', text)
        flashcards = []
        
        for sentence in sentences[:num_cards]:
            sentence = sentence.strip()
            if len(sentence) > 20:
                words = sentence.split()
                if len(words) > 5:
                    key_word = max(words, key=len)
                    front = sentence.replace(key_word, "_____")
                    flashcards.append({
                        "front": front,
                        "back": key_word,
                        "type": "fill_blank"
                    })
        
        return flashcards[:num_cards]
    
    def create_spaced_deck(self, flashcards: List[Dict], 
                           performance_data: Optional[Dict] = None) -> List[Dict]:
        """
        Organize flashcards for spaced repetition practice.
        
        Args:
            flashcards: List of flashcard dictionaries
            performance_data: Optional historical performance data
            
        Returns:
            Ordered list of flashcards for practice
        """
        performance_data = performance_data or {}
        
        for card in flashcards:
            card_id = card.get("front", "")[:50]
            past_performance = performance_data.get(card_id, {})
            
            correct = past_performance.get("correct", 0)
            total = past_performance.get("total", 0)
            
            if total == 0:
                card["priority"] = 1.0
                card["interval"] = 0
            else:
                accuracy = correct / total
                card["priority"] = 1.0 - accuracy
                card["interval"] = min(correct, 5)
        
        sorted_cards = sorted(flashcards, key=lambda x: (-x.get("priority", 0), x.get("interval", 0)))
        
        return sorted_cards
