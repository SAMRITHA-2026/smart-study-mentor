"""
Concept Extraction Agent - Sequential agent for summarizing and extracting key concepts
Uses Gemini AI to analyze text and identify important learning concepts.
"""

import json
import os
from typing import Any, Dict, List
from agents.base_agent import SequentialAgent

try:
    from google import genai
    from google.genai import types
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False


class ConceptExtractorAgent(SequentialAgent):
    """
    Sequential agent that extracts concepts from study materials.
    Processes content in sequence: chunk → summarize → extract concepts → compile.
    """
    
    def __init__(self):
        super().__init__(
            name="ConceptExtractorAgent",
            description="Summarizes chapters and identifies key concepts"
        )
        self.client = None
        if GENAI_AVAILABLE and os.environ.get("GEMINI_API_KEY"):
            self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    
    def _call_gemini(self, prompt: str, system_instruction: str = "") -> str:
        """Make a call to Gemini API"""
        if not self.client:
            return self._generate_fallback_response(prompt)
        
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
            return self._generate_fallback_response(prompt)
    
    def _generate_fallback_response(self, prompt: str) -> str:
        """Generate a basic response when API is unavailable"""
        return "Analysis pending - API key required for full functionality."
    
    def summarize_section(self, section: Dict[str, str]) -> Dict[str, Any]:
        """Summarize a single section of content"""
        content = section.get("content", "")
        section_id = section.get("id", "Unknown")
        
        prompt = f"""Analyze this educational content and provide:
1. A concise summary (2-3 sentences)
2. The main topic covered
3. Difficulty level (beginner/intermediate/advanced)

Content:
{content[:3000]}

Respond in this exact JSON format:
{{"summary": "...", "main_topic": "...", "difficulty": "..."}}"""

        system_instruction = "You are an expert educator. Analyze educational content and extract key information. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
            else:
                result = {
                    "summary": response[:200] if response else "Summary pending",
                    "main_topic": section_id,
                    "difficulty": "intermediate"
                }
        except json.JSONDecodeError:
            result = {
                "summary": response[:200] if response else "Summary pending",
                "main_topic": section_id,
                "difficulty": "intermediate"
            }
        
        result["section_id"] = section_id
        return result
    
    def extract_concepts(self, text: str) -> List[Dict[str, str]]:
        """Extract key concepts from text"""
        prompt = f"""From this educational text, identify the 5-10 most important concepts or terms that a student should understand.

Text:
{text[:4000]}

For each concept, provide:
1. The concept name
2. A brief definition/explanation
3. Its importance level (critical/important/supplementary)

Respond in this exact JSON format:
{{"concepts": [{{"name": "...", "definition": "...", "importance": "..."}}]}}"""

        system_instruction = "You are an expert educator specializing in identifying key learning concepts. Always respond with valid JSON."
        
        response = self._call_gemini(prompt, system_instruction)
        
        try:
            if "{" in response and "}" in response:
                json_str = response[response.find("{"):response.rfind("}")+1]
                result = json.loads(json_str)
                return result.get("concepts", [])
        except json.JSONDecodeError:
            pass
        
        return [{
            "name": "Key Concept",
            "definition": "Concept extraction requires API access",
            "importance": "critical"
        }]
    
    def extract_bullet_points(self, text: str) -> List[str]:
        """Extract main points as bullet points"""
        prompt = f"""Summarize the key points from this educational content as a bulleted list.
Provide 5-10 essential points that capture the most important information.

Content:
{text[:4000]}

Respond with just the bullet points, one per line, starting with a dash (-).
"""
        
        response = self._call_gemini(prompt)
        
        points = []
        for line in response.split('\n'):
            line = line.strip()
            if line.startswith('-') or line.startswith('•') or line.startswith('*'):
                points.append(line.lstrip('-•* ').strip())
        
        return points if points else ["Key points extraction requires API access"]
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute concept extraction pipeline.
        
        Input: {
            "cleaned_text": str,
            "sections": List[Dict],
            "formulas": List[str]
        }
        Output: {
            "chapter_summary": str,
            "section_summaries": List[Dict],
            "key_concepts": List[Dict],
            "bullet_points": List[str],
            "formulas": List[str],
            "topic_map": Dict
        }
        """
        trace = self.get_latest_trace()
        cleaned_text = input_data.get("cleaned_text", "")
        sections = input_data.get("sections", [])
        formulas = input_data.get("formulas", [])
        
        if trace:
            trace.add_step("summarize_sections", f"Summarizing {len(sections)} sections")
        
        section_summaries = []
        for section in sections[:10]:
            summary = self.summarize_section(section)
            section_summaries.append(summary)
        
        if trace:
            trace.add_step("extract_concepts", "Extracting key concepts")
        key_concepts = self.extract_concepts(cleaned_text)
        
        if trace:
            trace.add_step("extract_bullet_points", "Creating bullet point summary")
        bullet_points = self.extract_bullet_points(cleaned_text)
        
        chapter_summary = self._generate_chapter_summary(section_summaries)
        
        topic_map = self._build_topic_map(section_summaries, key_concepts)
        
        return {
            "chapter_summary": chapter_summary,
            "section_summaries": section_summaries,
            "key_concepts": key_concepts,
            "bullet_points": bullet_points,
            "formulas": formulas,
            "topic_map": topic_map,
            "status": "success"
        }
    
    def _generate_chapter_summary(self, section_summaries: List[Dict]) -> str:
        """Generate an overall chapter summary from section summaries"""
        if not section_summaries:
            return "No sections available for summary."
        
        summaries_text = "\n".join([
            f"- {s.get('main_topic', 'Topic')}: {s.get('summary', 'No summary')}"
            for s in section_summaries
        ])
        
        prompt = f"""Based on these section summaries, create a cohesive 3-4 sentence overview of the entire chapter/document:

{summaries_text}

Write a clear, educational summary that captures the main themes and learning objectives."""
        
        return self._call_gemini(prompt) or "Chapter summary pending"
    
    def _build_topic_map(self, section_summaries: List[Dict], concepts: List[Dict]) -> Dict[str, Any]:
        """Build a topic map showing relationships between concepts"""
        topics = {}
        
        for section in section_summaries:
            topic = section.get("main_topic", "General")
            if topic not in topics:
                topics[topic] = {
                    "difficulty": section.get("difficulty", "intermediate"),
                    "concepts": [],
                    "summary": section.get("summary", "")
                }
        
        for concept in concepts:
            concept_name = concept.get("name", "")
            for topic in topics:
                if any(word.lower() in topic.lower() for word in concept_name.split()):
                    topics[topic]["concepts"].append(concept_name)
                    break
            else:
                if topics:
                    first_topic = list(topics.keys())[0]
                    topics[first_topic]["concepts"].append(concept_name)
        
        return topics
