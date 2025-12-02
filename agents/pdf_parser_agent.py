"""
PDF Parser Agent - Extracts clean text from PDF documents
Uses PyPDF2 for text extraction and handles various PDF formats.
"""

import re
from typing import Any, Dict, List
from agents.base_agent import BaseAgent


class PDFParserAgent(BaseAgent):
    """
    PDF Parsing Agent that extracts and cleans text from PDF documents.
    Handles images, tables, and long PDFs by chunking content.
    """
    
    def __init__(self):
        super().__init__(
            name="PDFParserAgent",
            description="Extracts clean text from PDF documents"
        )
        self.chunk_size = 4000
    
    def extract_text_from_pdf(self, pdf_file) -> str:
        """Extract raw text from PDF file"""
        import PyPDF2
        
        try:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            text_content = []
            
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_content.append(f"\n--- Page {page_num + 1} ---\n{page_text}")
            
            return "\n".join(text_content)
        except Exception as e:
            raise Exception(f"Failed to extract text from PDF: {str(e)}")
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = re.sub(r'[^\x00-\x7F]+', ' ', text)
        text = text.strip()
        return text
    
    def extract_sections(self, text: str) -> List[Dict[str, str]]:
        """Extract sections/chapters from text based on common patterns"""
        sections = []
        
        section_patterns = [
            r'(?:Chapter|CHAPTER)\s*(\d+)[:\s]*(.+?)(?=(?:Chapter|CHAPTER)\s*\d+|$)',
            r'(?:Section|SECTION)\s*(\d+(?:\.\d+)?)[:\s]*(.+?)(?=(?:Section|SECTION)\s*\d+|$)',
            r'(?:Unit|UNIT)\s*(\d+)[:\s]*(.+?)(?=(?:Unit|UNIT)\s*\d+|$)',
            r'(\d+\.)\s*([A-Z][^.]+?)(?=\d+\.|$)'
        ]
        
        for pattern in section_patterns:
            matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
            if matches:
                for match in matches:
                    section_id = match[0].strip()
                    section_content = match[1].strip() if len(match) > 1 else ""
                    if len(section_content) > 50:
                        sections.append({
                            "id": section_id,
                            "content": section_content[:5000]
                        })
                break
        
        if not sections:
            chunks = self.chunk_text(text)
            for i, chunk in enumerate(chunks):
                sections.append({
                    "id": f"Section {i+1}",
                    "content": chunk
                })
        
        return sections
    
    def chunk_text(self, text: str, overlap: int = 200) -> List[str]:
        """Split text into overlapping chunks for processing"""
        words = text.split()
        chunks = []
        chunk_words = self.chunk_size // 5
        
        for i in range(0, len(words), chunk_words - overlap // 5):
            chunk = ' '.join(words[i:i + chunk_words])
            if chunk:
                chunks.append(chunk)
        
        return chunks if chunks else [text]
    
    def extract_formulas(self, text: str) -> List[str]:
        """Extract mathematical formulas and equations"""
        formulas = []
        
        formula_patterns = [
            r'[A-Za-z]+\s*=\s*[^.]+',
            r'\$[^$]+\$',
            r'\\begin\{equation\}.*?\\end\{equation\}',
            r'[A-Z]\s*[=<>≤≥]\s*[^.]+',
        ]
        
        for pattern in formula_patterns:
            matches = re.findall(pattern, text, re.DOTALL)
            formulas.extend([m.strip() for m in matches if len(m) < 200])
        
        return list(set(formulas))[:20]
    
    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main execution method for PDF parsing.
        
        Input: {"pdf_file": file_object} or {"pdf_text": raw_text}
        Output: {
            "raw_text": str,
            "cleaned_text": str,
            "sections": List[Dict],
            "formulas": List[str],
            "word_count": int,
            "page_count": int
        }
        """
        trace = self.get_latest_trace()
        
        if "pdf_file" in input_data:
            if trace:
                trace.add_step("extract_text", "Extracting text from PDF file")
            raw_text = self.extract_text_from_pdf(input_data["pdf_file"])
        elif "pdf_text" in input_data:
            raw_text = input_data["pdf_text"]
        else:
            raise ValueError("Input must contain 'pdf_file' or 'pdf_text'")
        
        if trace:
            trace.add_step("clean_text", "Cleaning and normalizing text")
        cleaned_text = self.clean_text(raw_text)
        
        if trace:
            trace.add_step("extract_sections", "Identifying document sections")
        sections = self.extract_sections(cleaned_text)
        
        if trace:
            trace.add_step("extract_formulas", "Extracting mathematical formulas")
        formulas = self.extract_formulas(cleaned_text)
        
        page_count = raw_text.count("--- Page")
        word_count = len(cleaned_text.split())
        
        return {
            "raw_text": raw_text,
            "cleaned_text": cleaned_text,
            "sections": sections,
            "formulas": formulas,
            "word_count": word_count,
            "page_count": page_count if page_count > 0 else 1,
            "status": "success"
        }
