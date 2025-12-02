"""
Quiz Generator Agent - Parallel agent for creating various quiz types
Generates MCQs, fill-in-blanks, short answers, and analytical questions.
"""

import json
import os
import random
from typing import Any, Dict, List
from agents.base_agent import ParallelAgent

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class QuizGeneratorAgent(ParallelAgent):
    """
    Parallel agent that generates multiple types of quiz questions.
    Runs MCQ, fill-blank, short-answer, and analytical question generators in parallel.
    """
    
    def __init__(self):
        super().__init__(
            name="QuizGeneratorAgent",
            description="Generates quizzes of multiple types in parallel"
        )
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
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
                    temperature=0.8,
                    max_output_tokens=3000
                )
            )
            return response.text or ""
        except Exception as e:
            return ""
    
    def generate_mcqs(self, content: str, concepts: List[Dict], num_questions: int = 5) -> List[Dict]:
        """Generate multiple choice questions"""
        concept_names = [c.get("name", "") for c in concepts[:5]]
        
        prompt = f"""Create {num_questions} multiple choice questions based on this educational content.
Focus on these key concepts: {', '.join(concept_names)}

Content:
{content[:3000]}

For each question provide:
- question: The question text
- options: Array of 4 options (A, B, C, D)
- correct_answer: The correct option letter
- explanation: Brief explanation of why this is correct
- difficulty: easy/medium/hard
- concept: Which concept this tests

Respond in this exact JSON format:
{{"questions": [{{"question": "...", "options": ["A. ...", "B. ...", "C. ...", "D. ..."], "correct_answer": "A", "explanation": "...", "difficulty": "medium", "concept": "..."}}]}}"""

        system_instruction = "You are an expert educator creating quiz questions. Create challenging but fair questions that test understanding. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
                questions = result.get("questions", [])
                for q in questions:
                    q["type"] = "mcq"
                return questions
        except json.JSONDecodeError:
            pass
        
        return self._generate_fallback_mcqs(concepts, num_questions)
    
    def _generate_fallback_mcqs(self, concepts: List[Dict], num_questions: int) -> List[Dict]:
        """Generate basic MCQs when API is unavailable"""
        questions = []
        for i, concept in enumerate(concepts[:num_questions]):
            questions.append({
                "type": "mcq",
                "question": f"Which of the following best describes {concept.get('name', 'this concept')}?",
                "options": [
                    f"A. {concept.get('definition', 'Definition A')[:50]}",
                    "B. An unrelated concept",
                    "C. A different interpretation",
                    "D. None of the above"
                ],
                "correct_answer": "A",
                "explanation": concept.get('definition', 'See the study material for explanation.'),
                "difficulty": "medium",
                "concept": concept.get('name', f'Concept {i+1}')
            })
        return questions
    
    def generate_fill_blanks(self, content: str, concepts: List[Dict], num_questions: int = 4) -> List[Dict]:
        """Generate fill-in-the-blank questions"""
        prompt = f"""Create {num_questions} fill-in-the-blank questions from this educational content.
Use underscores (___) to indicate where the blank should be.

Content:
{content[:2500]}

For each question provide:
- question: The sentence with ___ for the blank
- answer: The correct word/phrase that fills the blank
- hint: A helpful hint
- difficulty: easy/medium/hard
- concept: The concept being tested

Respond in this exact JSON format:
{{"questions": [{{"question": "The ___ is responsible for...", "answer": "correct term", "hint": "Think about...", "difficulty": "medium", "concept": "..."}}]}}"""

        system_instruction = "You are an expert educator. Create fill-in-the-blank questions that test key terminology and concepts. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
                questions = result.get("questions", [])
                for q in questions:
                    q["type"] = "fill_blank"
                return questions
        except json.JSONDecodeError:
            pass
        
        return self._generate_fallback_fill_blanks(concepts, num_questions)
    
    def _generate_fallback_fill_blanks(self, concepts: List[Dict], num_questions: int) -> List[Dict]:
        """Generate basic fill-in-blank questions when API is unavailable"""
        questions = []
        for i, concept in enumerate(concepts[:num_questions]):
            name = concept.get('name', f'Concept {i+1}')
            definition = concept.get('definition', 'is an important concept')
            questions.append({
                "type": "fill_blank",
                "question": f"The ___ {definition[:50]}...",
                "answer": name,
                "hint": f"This relates to {name}",
                "difficulty": "medium",
                "concept": name
            })
        return questions
    
    def generate_short_answers(self, content: str, concepts: List[Dict], num_questions: int = 3) -> List[Dict]:
        """Generate short answer questions"""
        prompt = f"""Create {num_questions} short answer questions from this educational content.
Questions should require 2-3 sentence responses.

Content:
{content[:2500]}

For each question provide:
- question: The question requiring a short answer
- sample_answer: An ideal answer (2-3 sentences)
- key_points: List of 2-3 points the answer should include
- difficulty: easy/medium/hard
- concept: The concept being tested

Respond in this exact JSON format:
{{"questions": [{{"question": "...", "sample_answer": "...", "key_points": ["point1", "point2"], "difficulty": "medium", "concept": "..."}}]}}"""

        system_instruction = "You are an expert educator. Create short answer questions that assess understanding and application of concepts. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
                questions = result.get("questions", [])
                for q in questions:
                    q["type"] = "short_answer"
                return questions
        except json.JSONDecodeError:
            pass
        
        return self._generate_fallback_short_answers(concepts, num_questions)
    
    def _generate_fallback_short_answers(self, concepts: List[Dict], num_questions: int) -> List[Dict]:
        """Generate basic short answer questions when API is unavailable"""
        questions = []
        for i, concept in enumerate(concepts[:num_questions]):
            name = concept.get('name', f'Concept {i+1}')
            definition = concept.get('definition', 'No definition available')
            questions.append({
                "type": "short_answer",
                "question": f"Explain {name} in your own words and provide an example of its application.",
                "sample_answer": definition,
                "key_points": [f"Definition of {name}", "Practical application", "Key characteristics"],
                "difficulty": "medium",
                "concept": name
            })
        return questions
    
    def generate_analytical(self, content: str, concepts: List[Dict], num_questions: int = 2) -> List[Dict]:
        """Generate analytical/scenario-based questions"""
        prompt = f"""Create {num_questions} analytical or scenario-based questions from this educational content.
These should require critical thinking and application of multiple concepts.

Content:
{content[:3000]}

For each question provide:
- question: A scenario or analytical question
- context: Brief context for the scenario
- sample_answer: A comprehensive sample answer
- evaluation_criteria: List of criteria for grading
- difficulty: medium/hard
- concepts: List of concepts being tested

Respond in this exact JSON format:
{{"questions": [{{"question": "...", "context": "...", "sample_answer": "...", "evaluation_criteria": ["criterion1", "criterion2"], "difficulty": "hard", "concepts": ["concept1", "concept2"]}}]}}"""

        system_instruction = "You are an expert educator. Create challenging analytical questions that require applying knowledge to real-world scenarios. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
                questions = result.get("questions", [])
                for q in questions:
                    q["type"] = "analytical"
                return questions
        except json.JSONDecodeError:
            pass
        
        return self._generate_fallback_analytical(concepts, num_questions)
    
    def _generate_fallback_analytical(self, concepts: List[Dict], num_questions: int) -> List[Dict]:
        """Generate basic analytical questions when API is unavailable"""
        questions = []
        concept_names = [c.get('name', '') for c in concepts[:3]]
        questions.append({
            "type": "analytical",
            "question": f"How do {', '.join(concept_names[:2])} relate to each other? Provide a real-world example.",
            "context": "Consider practical applications in your field of study.",
            "sample_answer": "These concepts are interconnected in several ways...",
            "evaluation_criteria": ["Clear explanation of relationships", "Practical example", "Critical analysis"],
            "difficulty": "hard",
            "concepts": concept_names[:2]
        })
        return questions
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute parallel quiz generation.
        
        Input: {
            "cleaned_text": str,
            "key_concepts": List[Dict],
            "difficulty_preference": str (optional)
        }
        Output: {
            "quiz_bank": {
                "mcqs": List[Dict],
                "fill_blanks": List[Dict],
                "short_answers": List[Dict],
                "analytical": List[Dict]
            },
            "total_questions": int,
            "by_difficulty": Dict
        }
        """
        trace = self.get_latest_trace()
        content = input_data.get("cleaned_text", "")
        concepts = input_data.get("key_concepts", [])
        
        if trace:
            trace.add_step("generate_mcqs", "Generating multiple choice questions")
        mcqs = self.generate_mcqs(content, concepts)
        
        if trace:
            trace.add_step("generate_fill_blanks", "Generating fill-in-the-blank questions")
        fill_blanks = self.generate_fill_blanks(content, concepts)
        
        if trace:
            trace.add_step("generate_short_answers", "Generating short answer questions")
        short_answers = self.generate_short_answers(content, concepts)
        
        if trace:
            trace.add_step("generate_analytical", "Generating analytical questions")
        analytical = self.generate_analytical(content, concepts)
        
        all_questions = mcqs + fill_blanks + short_answers + analytical
        
        by_difficulty = {"easy": 0, "medium": 0, "hard": 0}
        for q in all_questions:
            diff = q.get("difficulty", "medium")
            if diff in by_difficulty:
                by_difficulty[diff] += 1
        
        return {
            "quiz_bank": {
                "mcqs": mcqs,
                "fill_blanks": fill_blanks,
                "short_answers": short_answers,
                "analytical": analytical
            },
            "total_questions": len(all_questions),
            "by_difficulty": by_difficulty,
            "by_type": {
                "mcqs": len(mcqs),
                "fill_blanks": len(fill_blanks),
                "short_answers": len(short_answers),
                "analytical": len(analytical)
            },
            "status": "success"
        }
    
    def evaluate_answer(self, question: Dict, user_answer: str) -> Dict[str, Any]:
        """Evaluate a user's answer to a question"""
        q_type = question.get("type", "")
        
        if q_type == "mcq":
            correct = question.get("correct_answer", "").upper()
            user_letter = user_answer.strip().upper()
            if user_letter and user_letter[0] in "ABCD":
                user_letter = user_letter[0]
            is_correct = user_letter == correct
            return {
                "is_correct": is_correct,
                "score": 1.0 if is_correct else 0.0,
                "feedback": question.get("explanation", ""),
                "correct_answer": correct
            }
        
        elif q_type == "fill_blank":
            correct = question.get("answer", "").lower().strip()
            user_ans = user_answer.lower().strip()
            is_correct = correct in user_ans or user_ans in correct
            return {
                "is_correct": is_correct,
                "score": 1.0 if is_correct else 0.0,
                "feedback": f"Correct answer: {question.get('answer', '')}",
                "correct_answer": question.get("answer", "")
            }
        
        elif q_type in ["short_answer", "analytical"]:
            key_points = question.get("key_points", question.get("evaluation_criteria", []))
            if not key_points:
                return {
                    "is_correct": len(user_answer) > 20,
                    "score": 0.5 if len(user_answer) > 20 else 0.0,
                    "feedback": "Answer recorded for manual review.",
                    "sample_answer": question.get("sample_answer", "")
                }
            
            score = 0
            matched_points = []
            for point in key_points:
                if any(word.lower() in user_answer.lower() for word in point.split() if len(word) > 3):
                    score += 1
                    matched_points.append(point)
            
            final_score = score / len(key_points) if key_points else 0.5
            
            return {
                "is_correct": final_score >= 0.6,
                "score": final_score,
                "feedback": f"Matched criteria: {matched_points}" if matched_points else "Consider reviewing the key points.",
                "sample_answer": question.get("sample_answer", ""),
                "key_points_matched": matched_points
            }
        
        return {"is_correct": False, "score": 0.0, "feedback": "Unknown question type"}
